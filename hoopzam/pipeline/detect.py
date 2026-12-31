# runs the trained model on a clip and saves the boxe for each processed frame with an option to draw them
# every later step(trackng,court,teams) starts from these saved boxes
# saved so the slow detection never has to run twice on the same clip
import argparse
import json
import time
from pathlib import Path

import cv2

from hoopzam.core.clips import data_dir


def load_model(checkpoint):
    from rfdetr import RFDETRMedium

    return RFDETRMedium(pretrain_weights=str(checkpoint))

# turns all "player-..." labels into "player"
# turns all "ball-in-basket" labels into "ball"
# for tracking we only care about who and where not what the player is doing
def simple_label(name):
    name = str(name)
    if name.startswith("player"):
        return "player"
    if name.startswith("ball"):
        return "ball"
    return name


def to_rows(boxes, names, scores):
    return [
        {"box": [round(float(v), 1) for v in box], "label": simple_label(name), "score": round(float(s), 3)}
        for box, name, s in zip(boxes, names, scores)
    ]


def detect_frame(model, frame, threshold):
    # swaps the colour order of the frame
    # openCV stores colours as blue-green-red
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    detections = model.predict(rgb, threshold=threshold)
    return to_rows(detections.xyxy, detections.data["class_name"], detections.confidence)


def frame_step(video_fps, target_fps):
    return max(1, round(video_fps / target_fps))


def detect_clip(model, video, threshold, target_fps, tell=lambda done: None):
    capture = cv2.VideoCapture(str(video))
    video_fps = capture.get(cv2.CAP_PROP_FPS)
    step = frame_step(video_fps, target_fps)
    frames = []
    index = 0
    while True:
        # runs the model on every 4th frame, skips the others cheaply with grab() and saves each kept frames number/time
        if index % step == 0:
            ok, frame = capture.read()
            if not ok:
                break
            boxes = detect_frame(model, frame, threshold)
            frames.append({"frame": index, "time": round(index / video_fps, 3), "boxes": boxes})
            tell(len(frames))
        elif not capture.grab():
            break
        index += 1
    capture.release()
    return {"fps": video_fps, "step": step, "frames": frames}


def save_boxes(result, out_file):
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(result))


def load_boxes(in_file):
    return json.loads(Path(in_file).read_text())


def draw_boxes(video, result, out_file):
    capture = cv2.VideoCapture(str(video))
    size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    # writes the drawn video at 15 fps
    fps = result["fps"] / result["step"]
    writer = cv2.VideoWriter(str(out_file), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    wanted = {entry["frame"]: entry["boxes"] for entry in result["frames"]}
    index = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        if index in wanted:
            for row in wanted[index]:
                x1, y1, x2, y2 = (int(v) for v in row["box"])
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
                cv2.putText(frame, f"{row['label']} {row['score']:.2f}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
            writer.write(frame)
        index += 1
    capture.release()
    writer.release()


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("clip")
    parser.add_argument("--checkpoint", default=root / "models" / "detector" / "checkpoint_best_total.pth")
    parser.add_argument("--threshold", type=float, default=0.4)
    parser.add_argument("--fps", type=float, default=15)
    parser.add_argument("--out", default=root / "boxes")
    parser.add_argument("--draw", action="store_true")
    args = parser.parse_args()

    clip = Path(args.clip)
    out_file = Path(args.out) / clip.parent.name / f"{clip.stem}.json"
    model = load_model(args.checkpoint)
    started = time.perf_counter()
    result = detect_clip(model, clip, args.threshold, args.fps)
    seconds = time.perf_counter() - started
    save_boxes(result, out_file)
    print(f"{clip}: {len(result['frames'])} frames (every {result['step']}) in {seconds:.1f}s, saved {out_file}")
    if args.draw:
        drawn = out_file.with_suffix(".mp4")
        draw_boxes(clip, result, drawn)
        print(f"drew boxes into {drawn}")


if __name__ == "__main__":
    main()
