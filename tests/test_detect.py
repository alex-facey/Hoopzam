from types import SimpleNamespace

import cv2
import numpy as np

from hoopzam.pipeline.detect import detect_clip, draw_boxes, load_boxes, save_boxes, to_rows


class FakeModel:
    def predict(self, image, threshold):
        return SimpleNamespace(
            xyxy=[[5, 5, 20, 20]],
            data={"class_name": ["player"]},
            confidence=[0.9],
        )


def make_video(path, frames):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 48))
    for _ in range(frames):
        writer.write(np.zeros((48, 64, 3), dtype=np.uint8))
    writer.release()


def test_to_rows_rounds_and_labels():
    rows = to_rows([[10.123, 20.456, 30.0, 40.987]], ["player"], [0.87654])
    assert rows == [{"box": [10.1, 20.5, 30.0, 41.0], "label": "player", "score": 0.877}]


def test_to_rows_empty_frame():
    assert to_rows([], [], []) == []


def test_save_then_load_gives_same_boxes(tmp_path):
    frames = [
        [{"box": [1.0, 2.0, 3.0, 4.0], "label": "ball", "score": 0.5}],
        [],
    ]
    out_file = tmp_path / "game" / "1.json"
    save_boxes(frames, out_file)
    assert load_boxes(out_file) == frames


def test_detect_clip_gives_one_entry_per_frame(tmp_path):
    video = tmp_path / "clip.mp4"
    make_video(video, 5)
    frames = detect_clip(FakeModel(), video, 0.4)
    assert len(frames) == 5
    assert frames[0][0]["label"] == "player"


def test_draw_boxes_writes_a_video(tmp_path):
    video = tmp_path / "clip.mp4"
    make_video(video, 3)
    frames = detect_clip(FakeModel(), video, 0.4)
    drawn = tmp_path / "drawn.mp4"
    draw_boxes(video, frames, drawn)
    capture = cv2.VideoCapture(str(drawn))
    assert int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) == 3
    capture.release()
