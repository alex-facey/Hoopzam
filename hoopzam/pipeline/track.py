# turns seperate boxes into one path per person, plus one for the ball
# detector sees each frame alone and doesnt know who is who, matching plays need to knwo where each player went
import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from hoopzam.core.clips import data_dir
from hoopzam.pipeline.detect import load_boxes

PEOPLE = ("player", "referee")


def overlap(a, b):
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    shared = width * height
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return shared / (area_a + area_b - shared)


def centre(box):
    return np.array([(box[0] + box[2]) / 2, (box[1] + box[3]) / 2])


def feet(box):
    return np.array([(box[0] + box[2]) / 2, box[3]])


def height(box):
    return box[3] - box[1]

# when two boxes are almost identical -> keeps the 'surer' one
# detector often reports one person twice, this prevents one eprson getting two paths on accident
def drop_copies(rows, limit=0.9):
    kept = []
    for row in sorted(rows, key=lambda r: r["score"], reverse=True):
        if all(overlap(row["box"], other["box"]) < limit for other in kept):
            kept.append(row)
    return kept


def people_in(entry):
    return drop_copies([row for row in entry["boxes"] if row["label"] in PEOPLE])

# says the camera cut if fewer than 30% of the boxes line up with the last frame
# camera flashes turn the floor white and look like cuts
# players stay pyut in a flash so boxes are saffter to check then the whole picture
def is_cut(before, after, min_share=0.3):
    if not before or not after:
        return False
    still_there = sum(any(overlap(a["box"], b["box"]) > 0.1 for b in after) for a in before)
    return still_there / max(len(before), len(after)) < min_share


def split_shots(frames):
    shots = []
    before = []
    for entry in frames:
        people = people_in(entry)
        if not shots or is_cut(before, people):
            shots.append([])
        shots[-1].append({"frame": entry["frame"], "people": people, "balls": [r for r in entry["boxes"] if r["label"] == "ball"]})
        if people:
            before = people
    return shots

# runs ByteTrack on one shot and gives each person an ID
# ByteTrack guesses where each perosn will be next and matches boxes to the guess, label is a majority vote 
def link_people(shot, rate):
    import supervision as sv
    from trackers import ByteTrackTracker

    tracker = ByteTrackTracker(frame_rate=rate, minimum_consecutive_frames=1, track_activation_threshold=0.6)
    paths = {}
    for entry in shot:
        people = entry["people"]
        detections = sv.Detections(
            xyxy=np.array([p["box"] for p in people], dtype=float).reshape(-1, 4),
            confidence=np.array([p["score"] for p in people], dtype=float),
            class_id=np.array([PEOPLE.index(p["label"]) for p in people], dtype=int),
        )
        tracked = tracker.update(detections)
        for box, label, track_id in zip(tracked.xyxy, tracked.class_id, tracked.tracker_id):
            if track_id < 0:
                continue
            path = paths.setdefault(int(track_id), {"labels": [], "points": []})
            path["labels"].append(PEOPLE[label])
            path["points"].append({"frame": entry["frame"], "box": [float(v) for v in box]})
    return [
        {"label": Counter(path["labels"]).most_common(1)[0][0], "points": path["points"]}
        for path in paths.values()
    ]

# uses a players recent speed to guess whered they be later
# a hidden palyer keeps moving, swe should look where they were heading, not where they vanished 
def predict_feet(points, frame, look_back=5):
    recent = points[-look_back:]
    last = recent[-1]
    spot = feet(last["box"])
    if len(recent) < 2:
        return spot
    speed = (spot - feet(recent[0]["box"])) / (last["frame"] - recent[0]["frame"])
    return spot + speed * (frame - last["frame"])


def join_cost(first, second, max_gap, max_distance):
    end, start = first["points"][-1], second["points"][0]
    gap = start["frame"] - end["frame"]
    if first["label"] != second["label"] or not 0 < gap <= max_gap:
        return None
    size = height(end["box"])
    if not 0.6 < height(start["box"]) / size < 1.6:
        return None
    distance = np.linalg.norm(predict_feet(first["points"], start["frame"]) - feet(start["box"])) / size
    return distance if distance <= max_distance else None


def join_paths(paths, max_gap, max_distance=0.75):
    options = []
    for i, first in enumerate(paths):
        for j, second in enumerate(paths):
            # ranks possible joins by distance and how long the gap is 
            # with just distance, a path could skips its own piece and join to a later one
            cost = join_cost(first, second, max_gap, max_distance) if i != j else None
            if cost is not None:
                gap = second["points"][0]["frame"] - first["points"][-1]["frame"]
                options.append((cost + gap / max_gap, i, j))
    next_path = {}
    taken = set()
    for _, i, j in sorted(options):
        if i not in next_path and j not in taken:
            next_path[i] = j
            taken.add(j)
    joined = []
    for i, path in enumerate(paths):
        if i in taken:
            continue
        points = list(path["points"])
        while i in next_path:
            i = next_path[i]
            points += paths[i]["points"]
        joined.append({"label": path["label"], "points": points})
    return joined

# adds points in a straight line across short gaps and marks them 'filled'
# a straight line is a good guess for a small time but bad as time goes on
def fill_gaps(points, step, max_gap):
    filled = []
    for point in points:
        if filled:
            last = filled[-1]
            gap = point["frame"] - last["frame"]
            if step < gap <= max_gap:
                start, end = np.array(last["box"]), np.array(point["box"])
                for frame in range(last["frame"] + step, point["frame"], step):
                    share = (frame - last["frame"]) / gap
                    filled.append({"frame": frame, "box": (start + (end - start) * share).tolist(), "filled": True})
        filled.append({**point, "filled": False})
    return filled

# picks the chain of ball boxes witht the highest total confidence and no impossible jumps
# the detector sometimes sees a ball in the crowd with high confidence, a real ball cant cross the court in one frame so the speed limit rules those out
def follow_ball(shot, fps, max_speed=10):
    heights = [height(p["box"]) for entry in shot for p in entry["people"]]
    if not heights:
        return []
    reach = max_speed * float(np.median(heights)) / fps
    seen = [{"frame": entry["frame"], **ball} for entry in shot for ball in entry["balls"]]
    totals, previous = [], []
    for i, ball in enumerate(seen):
        best, best_from = 0.0, None
        for j in range(i):
            gap = ball["frame"] - seen[j]["frame"]
            if gap > 0 and np.linalg.norm(centre(ball["box"]) - centre(seen[j]["box"])) <= reach * gap and totals[j] > best:
                best, best_from = totals[j], j
        totals.append(best + ball["score"])
        previous.append(best_from)
    path = []
    i = int(np.argmax(totals)) if totals else None
    while i is not None:
        path.append({"frame": seen[i]["frame"], "box": seen[i]["box"]})
        i = previous[i]
    return path[::-1]


def round_boxes(points):
    return [{**point, "box": [round(float(v), 1) for v in point["box"]]} for point in points]


def track_clip(boxes, join_seconds=1.5, fill_seconds=1.0, min_points=5):
    fps, step = boxes["fps"], boxes["step"]
    people, ball = [], []
    for number, shot in enumerate(split_shots(boxes["frames"])):
        for path in join_paths(link_people(shot, fps / step), join_seconds * fps):
            if len(path["points"]) < min_points:
                continue
            points = round_boxes(fill_gaps(path["points"], step, join_seconds * fps))
            people.append({"id": len(people) + 1, "label": path["label"], "shot": number, "points": points})
        ball += round_boxes(fill_gaps(follow_ball(shot, fps), step, fill_seconds * fps))
    return {"fps": fps, "step": step, "frames": [f["frame"] for f in boxes["frames"]], "people": people, "ball": ball}


def save_tracks(tracks, out_file):
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(tracks))


def load_tracks(in_file):
    return json.loads(Path(in_file).read_text())


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("boxes")
    parser.add_argument("--out", default=root / "tracks")
    args = parser.parse_args()

    boxes_file = Path(args.boxes)
    tracks = track_clip(load_boxes(boxes_file))
    out_file = Path(args.out) / boxes_file.parent.name / boxes_file.name
    save_tracks(tracks, out_file)
    labels = Counter(path["label"] for path in tracks["people"])
    print(f"{boxes_file.name}: {labels['player']} player paths, {labels['referee']} referee paths, ball in {len(tracks['ball'])} of {len(tracks['frames'])} frames, saved {out_file}")


if __name__ == "__main__":
    main()
