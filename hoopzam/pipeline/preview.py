# draws the saved paths on the clip
# numbers can look fine while two players have swapped IDs, acctually watching the video is how you ctach it
import argparse
from pathlib import Path

import cv2

from hoopzam.core.clips import data_dir
from hoopzam.pipeline.track import load_tracks

COLOURS = [
    (80, 200, 255), (255, 160, 60), (120, 255, 120), (200, 110, 255), (255, 255, 90),
    (90, 120, 255), (190, 255, 200), (255, 120, 180), (60, 230, 200), (200, 200, 255),
]
REFEREE = (170, 170, 170)
BALL = (0, 140, 255)


def path_colour(path):
    return REFEREE if path["label"] == "referee" else COLOURS[(path["id"] - 1) % len(COLOURS)]


def feet_pixel(box):
    return int((box[0] + box[2]) / 2), int(box[3])


def trail(points, frame, length):
    return [feet_pixel(p["box"]) for p in points if frame - length <= p["frame"] <= frame]


def draw_person(image, path, frame, length):
    now = next((p for p in path["points"] if p["frame"] == frame), None)
    if now is None:
        return
    colour = path_colour(path)
    spots = trail(path["points"], frame, length)
    for i in range(1, len(spots)):
        cv2.line(image, spots[i - 1], spots[i], colour, 1 + round(3 * i / len(spots)), cv2.LINE_AA)
    x, y = feet_pixel(now["box"])
    width = max(8, int((now["box"][2] - now["box"][0]) * 0.45))
    cv2.ellipse(image, (x, y), (width, max(3, width // 3)), 0, 0, 360, colour, 2, cv2.LINE_AA)
    cv2.putText(image, str(path["id"]), (x - 8, y + width // 3 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(image, str(path["id"]), (x - 8, y + width // 3 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, colour, 2, cv2.LINE_AA)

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
        draw_person(image, path, frame, trail_seconds * tracks["fps"])
    draw_ball(image, tracks["ball"], frame)
    return image


def make_preview(video, tracks, out_file):
    capture = cv2.VideoCapture(str(video))
    size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    Path(out_file).parent.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(out_file), cv2.VideoWriter_fourcc(*"mp4v"), tracks["fps"] / tracks["step"], size)
    wanted = set(tracks["frames"])
    index = 0
    while capture.grab():
        if index in wanted:
            _, image = capture.retrieve()
            writer.write(draw_frame(image, tracks, index))
        index += 1
    capture.release()
    writer.release()


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("clip")
    parser.add_argument("--tracks", default=root / "tracks")
    parser.add_argument("--out", default=root / "previews")
    args = parser.parse_args()

    clip = Path(args.clip)
    tracks = load_tracks(Path(args.tracks) / clip.parent.name / f"{clip.stem}.json")
    out_file = Path(args.out) / clip.parent.name / f"{clip.stem}.mp4"
    make_preview(clip, tracks, out_file)
    print(f"saved {out_file}")


if __name__ == "__main__":
    main()
