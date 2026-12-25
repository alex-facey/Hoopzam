from types import SimpleNamespace

import cv2
import numpy as np

from hoopzam.pipeline.detect import detect_clip, draw_boxes, frame_step, load_boxes, save_boxes, simple_label, to_rows


class FakeModel:
    def predict(self, image, threshold):
        return SimpleNamespace(
            xyxy=[[5, 5, 20, 20]],
            data={"class_name": ["player"]},
            confidence=[0.9],
        )


def make_video(path, frames, fps=10):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (64, 48))
    for _ in range(frames):
        writer.write(np.zeros((48, 64, 3), dtype=np.uint8))
    writer.release()


def test_to_rows_rounds_and_labels():
    rows = to_rows([[10.123, 20.456, 30.0, 40.987]], ["player"], [0.87654])
    assert rows == [{"box": [10.1, 20.5, 30.0, 41.0], "label": "player", "score": 0.877}]


def test_player_actions_count_as_players():
    for name in ["player", "player-in-possession", "player-jump-shot", "player-layup-dunk", "player-shot-block"]:
        assert simple_label(name) == "player"


def test_ball_in_basket_counts_as_ball():
    assert simple_label("ball-in-basket") == "ball"
    assert simple_label("ball") == "ball"


def test_other_labels_stay_the_same():
    for name in ["referee", "rim", "number"]:
        assert simple_label(name) == name


def test_to_rows_simplifies_labels():
    rows = to_rows([[0, 0, 1, 1]], ["player-jump-shot"], [0.5])
    assert rows[0]["label"] == "player"


def test_to_rows_empty_frame():
    assert to_rows([], [], []) == []


def test_save_then_load_gives_same_boxes(tmp_path):
    result = {
        "fps": 60.0,
        "step": 4,
        "frames": [
            {"frame": 0, "time": 0.0, "boxes": [{"box": [1.0, 2.0, 3.0, 4.0], "label": "ball", "score": 0.5}]},
            {"frame": 4, "time": 0.067, "boxes": []},
        ],
    }
    out_file = tmp_path / "game" / "1.json"
    save_boxes(result, out_file)
    assert load_boxes(out_file) == result


def test_frame_step_for_60_fps_at_15_is_every_4th():
    assert frame_step(60, 15) == 4


def test_frame_step_never_below_one():
    assert frame_step(10, 15) == 1


def test_detect_clip_keeps_real_frame_numbers_and_times(tmp_path):
    video = tmp_path / "clip.mp4"
    make_video(video, 9, fps=60)
    result = detect_clip(FakeModel(), video, 0.4, 15)
    assert result["step"] == 4
    assert [f["frame"] for f in result["frames"]] == [0, 4, 8]
    assert [f["time"] for f in result["frames"]] == [0.0, 0.067, 0.133]
    assert result["frames"][0]["boxes"][0]["label"] == "player"


def test_detect_clip_every_frame_when_fps_is_low(tmp_path):
    video = tmp_path / "clip.mp4"
    make_video(video, 5)
    result = detect_clip(FakeModel(), video, 0.4, 15)
    assert [f["frame"] for f in result["frames"]] == [0, 1, 2, 3, 4]


def test_draw_boxes_writes_only_processed_frames(tmp_path):
    video = tmp_path / "clip.mp4"
    make_video(video, 9, fps=60)
    result = detect_clip(FakeModel(), video, 0.4, 15)
    drawn = tmp_path / "drawn.mp4"
    draw_boxes(video, result, drawn)
    capture = cv2.VideoCapture(str(drawn))
    assert int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) == 3
    assert capture.get(cv2.CAP_PROP_FPS) == 15
    capture.release()
