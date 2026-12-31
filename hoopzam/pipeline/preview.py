# draws the saved paths on the clip
# numbers can look fine while two players have swapped IDs, acctually watching the video is how you ctach it
import argparse
from pathlib import Path

import cv2
import numpy as np

from hoopzam.core.clips import data_dir
from hoopzam.core.search import load_library, search_clip
from hoopzam.pipeline.court import LENGTH, WIDTH, convert, load_court
from hoopzam.pipeline.track import load_tracks

COLOURS = [
    (80, 200, 255), (255, 160, 60), (120, 255, 120), (200, 110, 255), (255, 255, 90),
    (90, 120, 255), (190, 255, 200), (255, 120, 180), (60, 230, 200), (200, 200, 255),
]
REFEREE = (170, 170, 170)
BALL = (0, 140, 255)
COURT = (0, 255, 0)
TEAM_COLOURS = {
    "white": (255, 255, 255), "black": (20, 20, 20), "gray": (175, 175, 175), "red": (50, 50, 235),
    "maroon": (60, 30, 150), "orange": (30, 125, 255), "yellow": (40, 215, 255), "green": (80, 190, 40),
    "teal": (190, 180, 30), "light blue": (255, 200, 110), "blue": (240, 110, 30), "navy": (130, 60, 20),
    "purple": (190, 60, 130), "pink": (190, 120, 255),
}
NO_TEAM = (255, 0, 255)
POINT = (0, 0, 255)
MATCH_FPS = 15
MATCH_HEIGHT = 480

# picks the ring color: grey for refs, the team colour for players and pin kif tema is unknown
def path_colour(path, teams=None):
    if path["label"] == "referee":
        return REFEREE
    if not teams:
        return COLOURS[(path["id"] - 1) % len(COLOURS)]
    return TEAM_COLOURS[teams[path["team"] - 1]["colour"]] if path["team"] else NO_TEAM


def outline(colour):
    return (0, 0, 0) if sum(colour) > 380 else (255, 255, 255)


def feet_pixel(box):
    return int((box[0] + box[2]) / 2), int(box[3])


def trail(points, frame, length):
    return [feet_pixel(p["box"]) for p in points if frame - length <= p["frame"] <= frame]


def draw_person(image, path, frame, length, teams=None):
    now = next((p for p in path["points"] if p["frame"] == frame), None)
    if now is None:
        return
    colour = path_colour(path, teams)
    edge = outline(colour)
    referee = bool(teams) and path["label"] == "referee"
    spots = [] if referee else trail(path["points"], frame, length)
    if teams:
        for i in range(1, len(spots)):
            cv2.line(image, spots[i - 1], spots[i], edge, 3 + round(3 * i / len(spots)), cv2.LINE_AA)
    for i in range(1, len(spots)):
        cv2.line(image, spots[i - 1], spots[i], colour, 1 + round(3 * i / len(spots)), cv2.LINE_AA)
    x, y = feet_pixel(now["box"])
    width = max(8, int((now["box"][2] - now["box"][0]) * 0.45))
    if teams and not referee:
        cv2.ellipse(image, (x, y), (width, max(3, width // 3)), 0, 0, 360, edge, 6, cv2.LINE_AA)
    cv2.ellipse(image, (x, y), (width, max(3, width // 3)), 0, 0, 360, colour, 1 if referee else 3 if teams else 2, cv2.LINE_AA)
    text = "ref" if referee else str(path["id"])
    cv2.putText(image, text, (x - 8, y + width // 3 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, edge, 4, cv2.LINE_AA)
    cv2.putText(image, text, (x - 8, y + width // 3 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, colour, 2, cv2.LINE_AA)

# draws a thick circle for a ball that was seen and a thin one for a fileld in spot 
def draw_ball(image, ball, frame):
    now = next((p for p in ball if p["frame"] == frame), None)
    if now is None:
        return
    x1, y1, x2, y2 = now["box"]
    spot = (int((x1 + x2) / 2), int((y1 + y2) / 2))
    cv2.circle(image, spot, max(8, int((x2 - x1) * 0.7)), BALL, 1 if now["filled"] else 3, cv2.LINE_AA)


def draw_frame(image, tracks, frame, trail_seconds=1.0):
    for path in tracks["people"]:
        draw_person(image, path, frame, trail_seconds * tracks["fps"], tracks.get("teams"))
    draw_ball(image, tracks["ball"], frame)
    return image


def arc(x, y, radius, start, end):
    angles = np.radians(np.linspace(start, end, 60))
    return np.stack([x + radius * np.cos(angles), y + radius * np.sin(angles)], axis=1)


def straight(x1, y1, x2, y2):
    return np.linspace((x1, y1), (x2, y2), 60)


def court_lines():
    turn = np.degrees(np.arcsin(22 / 23.75))
    half = [
        straight(0, 0, 47, 0), straight(0, 50, 47, 50), straight(0, 0, 0, 50),
        straight(0, 17, 19, 17), straight(0, 33, 19, 33), straight(19, 17, 19, 33),
        straight(0, 3, 14.2, 3), straight(0, 47, 14.2, 47),
        arc(5.25, 25, 23.75, -turn, turn), arc(5.25, 25, 4, -90, 90), arc(19, 25, 6, -90, 90),
    ]
    other = [np.stack([LENGTH - line[:, 0], line[:, 1]], axis=1) for line in half]
    return half + other + [straight(47, 0, 47, WIDTH), arc(47, 25, 6, 0, 360)]

# draws the real court lines back onto the video
# this is for esting/checking
def draw_court(image, matrix, points, min_score=0.5):
    if matrix is None:
        cv2.putText(image, "court not read", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, POINT, 2, cv2.LINE_AA)
        return
    height, width = image.shape[:2]
    back = np.linalg.inv(np.asarray(matrix, dtype=float))
    middle = convert(matrix, [[width / 2, height * 0.6]])[0]
    in_front = np.sign(back[2] @ [*middle, 1])
    for line in court_lines():
        depth = (line @ back[2, :2] + back[2, 2]) * in_front
        line = line[depth > 0]
        if len(line) < 2:
            continue
        spots = convert(back, line)
        near = (np.abs(spots - [width / 2, height / 2]) < [width, height]).all(axis=1)
        for i in range(1, len(spots)):
            if near[i - 1] and near[i]:
                cv2.line(image, tuple(map(int, spots[i - 1])), tuple(map(int, spots[i])), COURT, 1, cv2.LINE_AA)
    for point in points:
        if point["score"] >= min_score:
            cv2.circle(image, tuple(map(int, point["spot"])), 5, POINT, 2, cv2.LINE_AA)


def make_preview(video, tracks, out_file, court=None):
    capture = cv2.VideoCapture(str(video))
    size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    Path(out_file).parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out_file), cv2.VideoWriter_fourcc(*"mp4v"), tracks["fps"] / tracks["step"], size)
    wanted = set(tracks["frames"])
    index = 0
    while capture.grab():
        if index in wanted:
            _, image = capture.retrieve()
            if court:
                draw_court(image, court[1].get(index), court[0].get(index, []))
            writer.write(draw_frame(image, tracks, index))
        index += 1
    capture.release()
    writer.release()


def window_frames(start, end, processed, fps):
    processed = np.asarray(processed)
    times = start + np.arange(round((end - start) * MATCH_FPS)) / MATCH_FPS
    return [int(processed[np.abs(processed - time * fps).argmin()]) for time in times]


def read_frames(video, wanted):
    capture = cv2.VideoCapture(str(video))
    images = {}
    index = 0
    while index <= max(wanted) and capture.grab():
        if index in wanted:
            images[index] = capture.retrieve()[1]
        index += 1
    capture.release()
    return images


def match_side(video, tracks, start, end, numbers, title):
    frames = window_frames(start, end, tracks["frames"], tracks["fps"])
    images = read_frames(video, set(frames))
    shown = []
    for frame in frames:
        image = images[frame].copy()
        for path in tracks["people"]:
            if path["id"] in numbers:
                draw_person(image, {**path, "id": numbers[path["id"]], "label": "player"}, frame, tracks["fps"])
        width = round(image.shape[1] * MATCH_HEIGHT / image.shape[0])
        image = cv2.resize(image, (width, MATCH_HEIGHT))
        cv2.putText(image, title, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 5, cv2.LINE_AA)
        cv2.putText(image, title, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        shown.append(image)
    return shown


def save_video(images, out_file, fps):
    Path(out_file).parent.mkdir(parents=True, exist_ok=True)
    size = (images[0].shape[1], images[0].shape[0])
    writer = cv2.VideoWriter(str(out_file), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for image in images:
        writer.write(image)
    writer.release()


def make_match_preview(root, clip, out_folder):
    results = search_clip(load_library(root / "library.db"), clip, top=1)
    if not results:
        raise SystemExit(f"no plays for {clip}")
    found = results[0]
    mirrored = " (mirrored)" if found["flipped"] else ""
    sides = [
        (clip, found["query_start"], found["query_end"], {mine: n for n, (mine, _, _) in enumerate(found["pairs"], start=1)}, "your clip"),
        (found["clip"], found["start"], found["end"], {theirs: n for n, (_, theirs, _) in enumerate(found["pairs"], start=1)}, f"match{mirrored}"),
    ]
    shown = []
    for name, start, end, numbers, title in sides:
        tracks = load_tracks(root / "library" / "teams" / Path(name).with_suffix(".json"))
        shown.append(match_side(root / "clips" / name, tracks, start, end, numbers, f"{title}: {name} {start:.1f}s to {end:.1f}s"))
    out_file = Path(out_folder) / "matches" / f"{Path(clip).parent.name}_{Path(clip).stem}.mp4"
    save_video([np.hstack(pair) for pair in zip(*shown)], out_file, MATCH_FPS)
    print(f"{clip} and {found['clip']}: {found['score']:.2f} ft{mirrored}, saved {out_file}")


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("clip")
    parser.add_argument("--tracks", default=root / "tracks")
    parser.add_argument("--court", default=root / "court")
    parser.add_argument("--lines", action="store_true")
    parser.add_argument("--teams", action="store_true")
    parser.add_argument("--match", action="store_true")
    parser.add_argument("--out", default=root / "previews")
    args = parser.parse_args()

    if args.match:
        make_match_preview(root, args.clip, args.out)
        return

    clip = Path(args.clip)
    tracks = load_tracks((root / "teams" if args.teams else Path(args.tracks)) / clip.parent.name / f"{clip.stem}.json")
    court = load_court(Path(args.court) / clip.parent.name / f"{clip.stem}.json") if args.lines else None
    out_file = Path(args.out) / clip.parent.name / f"{clip.stem}{'_teams' if args.teams else ''}{'_court' if court else ''}.mp4"
    make_preview(clip, tracks, out_file, court)
    print(f"saved {out_file}")


if __name__ == "__main__":
    main()
