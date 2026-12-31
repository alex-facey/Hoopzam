# works out where the court is in eveyr single frame
# the camera moves so the same pixel means a different spot each time
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from hoopzam.core.clips import data_dir
from hoopzam.pipeline.detect import load_boxes
from hoopzam.pipeline.track import split_shots

LENGTH, WIDTH = 94.0, 50.0

LEFT_END = [
    (0, 0), (0, 3), (0, 17), (0, 33), (0, 47), (0, 50),
    (5.25, 25), (14, 3), (14, 47), (19, 17), (19, 25), (19, 33),
    (28, 0), (29, 25), (28, 50),
]
HALFWAY = [(47, 0), (47, 25), (47, 50)]
RIGHT_END = [
    (66, 0), (65, 25), (66, 50), (75, 17), (75, 25), (75, 33),
    (80, 3), (80, 47), (88.75, 25),
    (94, 0), (94, 3), (94, 17), (94, 33), (94, 47), (94, 50),
]
# list of the 33 points on a real court measured in feet
# the modekl only says where points are in the picture we need the real positions to connect the two
COURT_POINTS = np.array(LEFT_END + HALFWAY + RIGHT_END, dtype=float)
# names the two points to leave out: under the baskets
NOT_PAINTED = (6, 26)
FAST_EVERY = 3
FAST_REACH = 8


def load_model(checkpoint):
    from rfdetr import RFDETRKeypointPreview

    return RFDETRKeypointPreview(pretrain_weights=str(checkpoint))


def find_points(model, frame, threshold=0.3):
    found = model.predict(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), threshold=threshold)
    if len(found) == 0:
        return []
    best = int(np.argmax(found.detection_confidence))
    return [
        {"id": i, "spot": [round(float(v), 1) for v in spot], "score": round(float(score), 3)}
        for i, (spot, score) in enumerate(zip(found.xy[best], found.keypoint_confidence[best]))
    ]

# uses the matrix to turn pixels into court feet
# far away things look smaller so you cant jsut multiply by one number
def convert(matrix, spots):
    spots = np.asarray(spots, dtype=float).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(spots, np.asarray(matrix, dtype=float)).reshape(-1, 2)


def fit_court(points, min_score=0.5, max_error=1.5, min_points=5):
    good = [p for p in points if p["score"] >= min_score and p["id"] not in NOT_PAINTED]
    if len(good) < min_points:
        return None
    pixels = np.array([p["spot"] for p in good], dtype=float)
    court = COURT_POINTS[[p["id"] for p in good]]
    # find the matrix most poitns agree on, one badly wrong point would bend the hwole court 
    # points that disagree by more than 1.5ft are ignored 
    matrix, agree = cv2.findHomography(pixels, court, cv2.RANSAC, max_error)
    if matrix is None or agree.sum() < min_points:
        return None
    used = court[agree.ravel() == 1]
    # gives up if all the points are on one line
    # points on one line say nothign about the  cours other direction so the answer would just be a guess
    if np.linalg.matrix_rank(used - used.mean(axis=0), tol=5) < 2:
        return None
    return matrix

# blends each frame with yp to 8 frames on each side
# each frame is read alone, if the court were to 'shake' it woudl look like the players were shaking too
def smooth_fits(frames, fits, reach=5):
    smoothed = []
    for i, frame in enumerate(frames):
        near = [j for j in range(max(0, i - reach), min(len(frames), i + reach + 1)) if fits[j] is not None]
        between = any(j <= i for j in near) and any(j >= i for j in near)
        if len(near) < 3 or not between:
            smoothed.append(None)
            continue
        centre = min(near, key=lambda j: abs(j - i))
        middle_x = convert(fits[centre], [[640, 450]])[0][0]
        side = slice(0, 18) if middle_x < LENGTH / 2 else slice(15, 33)
        court = COURT_POINTS[side]
        seen = np.array([convert(np.linalg.inv(fits[j]), court).ravel() for j in near])
        typical = np.median(np.abs(seen - np.median(seen, axis=0)), axis=1)
        keep = typical <= max(20.0, 3 * float(np.median(typical)))
        times = np.array([frames[j] - frame for j in near], dtype=float) / max(1, frames[near[-1]] - frames[near[0]])
        if keep.sum() < 3:
            smoothed.append(None)
            continue
        # follows each point along a curved line
        curve = np.polyfit(times[keep], seen[keep], 2 if keep.sum() >= 5 else 1)
        matrix, _ = cv2.findHomography(curve[-1].reshape(-1, 2), court)
        smoothed.append(matrix)
    return smoothed

# picks every 3rd tracked frame for uploads plus the last one
# the court model was the slowest part, and smoothing can fill in the skipped frames
def frames_to_read(frames, every):
    return sorted({*frames[::every], *frames[-1:]})


def read_points(model, video, frames, tell=lambda done: None):
    wanted = set(frames)
    capture = cv2.VideoCapture(str(video))
    found = {}
    index = 0
    while capture.grab():
        if index in wanted:
            _, image = capture.retrieve()
            found[index] = find_points(model, image)
            tell(len(found))
        index += 1
    capture.release()
    return found


def map_clip(found, boxes, reach=5):
    courts = {}
    for shot in split_shots(boxes["frames"]):
        frames = [entry["frame"] for entry in shot]
        fits = [fit_court(found.get(frame, [])) for frame in frames]
        for frame, matrix in zip(frames, smooth_fits(frames, fits, reach)):
            courts[frame] = None if matrix is None else matrix.tolist()
    return courts


def save_court(found, courts, out_file):
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"frame": f, "points": found.get(f, []), "matrix": courts[f]} for f in sorted(courts)]
    out_file.write_text(json.dumps(rows))


def load_court(in_file):
    rows = json.loads(Path(in_file).read_text())
    return {r["frame"]: r["points"] for r in rows}, {r["frame"]: r["matrix"] for r in rows}


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("clip")
    parser.add_argument("--checkpoint", default=root / "models" / "court" / "checkpoint_best_total.pth")
    parser.add_argument("--boxes", default=root / "boxes")
    parser.add_argument("--out", default=root / "court")
    args = parser.parse_args()

    clip = Path(args.clip)
    name = Path(clip.parent.name) / f"{clip.stem}.json"
    boxes = load_boxes(Path(args.boxes) / name)
    found = read_points(load_model(args.checkpoint), clip, [f["frame"] for f in boxes["frames"]])
    courts = map_clip(found, boxes)
    save_court(found, courts, Path(args.out) / name)
    readable = sum(matrix is not None for matrix in courts.values())
    print(f"{clip.name}: court read in {readable} of {len(courts)} frames, saved {Path(args.out) / name}")


if __name__ == "__main__":
    main()
