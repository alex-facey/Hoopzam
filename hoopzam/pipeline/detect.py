import argparse
import json
from pathlib import Path

import cv2

from hoopzam.core.clips import data_dir


def load_model(checkpoint):
    from rfdetr import RFDETRMedium

    return RFDETRMedium(pretrain_weights=str(checkpoint))


def to_rows(boxes, names, scores):
    return [
        {"box": [round(float(v), 1) for v in box], "label": str(name), "score": round(float(s), 3)}
        for box, name, s in zip(boxes, names, scores)
    ]


def detect_frame(model, frame, threshold):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    detections = model.predict(rgb, threshold=threshold)
    return to_rows(detections.xyxy, detections.data["class_name"], detections.confidence)


def detect_clip(model, video, threshold):
    capture = cv2.VideoCapture(str(video))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(detect_frame(model, frame, threshold))
    capture.release()
    return frames


def save_boxes(frames, out_file):
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps({"frames": frames}))


def load_boxes(in_file):
    return json.loads(Path(in_file).read_text())["frames"]


def draw_boxes(video, frames, out_file):
    capture = cv2.VideoCapture(str(video))
    fps = capture.get(cv2.CAP_PROP_FPS)
    size = (int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    writer = cv2.VideoWriter(str(out_file), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for rows in frames:
        ok, frame = capture.read()
        if not ok:
            break
        for row in rows:
            x1, y1, x2, y2 = (int(v) for v in row["box"])
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
            cv2.putText(frame, f"{row['label']} {row['score']:.2f}", (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        writer.write(frame)
    capture.release()
    writer.release()


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("clip")
    parser.add_argument("--checkpoint", default=root / "models" / "detector" / "checkpoint_best_total.pth")
    parser.add_argument("--threshold", type=float, default=0.4)
    parser.add_argument("--out", default=root / "boxes")
    parser.add_argument("--draw", action="store_true")
    args = parser.parse_args()

    clip = Path(args.clip)
    out_file = Path(args.out) / clip.parent.name / f"{clip.stem}.json"
    model = load_model(args.checkpoint)
    frames = detect_clip(model, clip, args.threshold)
    save_boxes(frames, out_file)
    print(f"{clip}: {len(frames)} frames, saved {out_file}")
    if args.draw:
        drawn = out_file.with_suffix(".mp4")
        draw_boxes(clip, frames, drawn)
        print(f"drew boxes into {drawn}")


if __name__ == "__main__":
    main()
