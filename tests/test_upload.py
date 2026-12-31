import json
import shutil
import time

import cv2
import numpy as np
import pytest

from hoopzam.pipeline import upload
from hoopzam.pipeline.upload import CLOSED, STOPPED, Unusable, Uploads, check_length, find_parts, lit_area, picture_area, process_upload, read_court, save_part, tracked_frames, usable_parts, video_seconds

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is not installed")


def scene(seconds, colour, seed=0):
    rng = np.random.default_rng(seed)
    pictures = np.full((round(seconds * upload.LOOK_FPS), 90, 160, 3), colour, dtype=np.uint8)
    return np.clip(pictures + rng.integers(-12, 13, pictures.shape), 0, 255).astype(np.uint8)


def write_video(file, seconds, fps=30, size=(320, 240), border=30):
    writer = cv2.VideoWriter(str(file), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for i in range(round(seconds * fps)):
        image = np.zeros((size[1], size[0], 3), dtype=np.uint8)
        image[border:size[1] - border] = (60, 140, 200)
        image[border + 40:border + 80, 20 + i % 200:60 + i % 200] = (220, 220, 220)
        writer.write(image)
    writer.release()
    return file


def test_black_borders_are_left_out_even_with_a_little_text_on_them():
    brightest = np.zeros((120, 200), dtype=np.uint8)
    brightest[10:100, 20:180] = 150
    brightest[104:108, 30:50] = 255
    assert lit_area(brightest) == (20, 10, 160, 90)


def test_a_black_video_says_so():
    with pytest.raises(Unusable, match="black"):
        lit_area(np.zeros((120, 200), dtype=np.uint8))


def test_a_camera_change_splits_the_clip_and_the_longest_part_comes_first():
    parts = find_parts(np.concatenate([scene(6, (60, 140, 200)), scene(8, (160, 60, 40), 1)]))
    assert len(parts) == 2
    assert parts[0] == pytest.approx((6, 14), abs=0.3)
    assert parts[1] == pytest.approx((0, 6), abs=0.3)


def test_a_camera_flash_is_not_a_camera_change():
    pictures = scene(8, (60, 140, 200))
    pictures[50:52] = 255
    assert find_parts(pictures) == [(0, 8)]


def test_a_paused_stretch_is_left_out():
    playing = scene(6, (60, 140, 200))
    paused = np.repeat(playing[:1], 30, axis=0)
    assert find_parts(np.concatenate([paused, playing])) == [pytest.approx((2, 8), abs=0.1)]


def test_only_parts_of_5_seconds_are_used():
    assert usable_parts([(0, 9), (10, 15), (16, 20)]) == [(0, 9), (10, 15)]
    with pytest.raises(Unusable, match="3.2 seconds"):
        usable_parts([(1.0, 4.2)])
    with pytest.raises(Unusable, match="0.0 seconds"):
        usable_parts([])


def test_length_limits_are_explained():
    check_length(5.0)
    check_length(30.0)
    with pytest.raises(Unusable, match="at least 5"):
        check_length(4.4)
    with pytest.raises(Unusable, match="Trim it to one play"):
        check_length(95)


@needs_ffmpeg
def test_a_file_that_is_not_a_video_says_so(tmp_path):
    (tmp_path / "notes").write_text("just some text")
    cv2.imwrite(str(tmp_path / "photo.png"), np.full((90, 160, 3), 120, dtype=np.uint8))
    for name in ("notes", "photo.png"):
        with pytest.raises(Unusable, match="isn't a video"):
            video_seconds(tmp_path / name)


@needs_ffmpeg
def test_a_part_is_cropped_and_resized(tmp_path):
    video = write_video(tmp_path / "raw.mp4", 6)
    area, size, fps = picture_area(video)
    assert (area, size, fps) == ((0, 30, 320, 180), (320, 240), 30)
    save_part(video, area, fps, (0.5, 5.5), tmp_path / "clip.mp4")
    capture = cv2.VideoCapture(str(tmp_path / "clip.mp4"))
    assert (capture.get(cv2.CAP_PROP_FRAME_WIDTH), capture.get(cv2.CAP_PROP_FRAME_HEIGHT)) == (1280, 720)
    ok, image = capture.read()
    assert ok and image[3].mean() > 60
    capture.release()
    assert len(tracked_frames(tmp_path / "clip.mp4")[0]) == 75


@pytest.mark.parametrize("readable, looked_at", [(False, 5), (True, 26)])
def test_an_unreadable_court_is_given_up_on_after_a_few_frames(tmp_path, monkeypatch, readable, looked_at):
    video = write_video(tmp_path / "clip.mp4", 5)
    seen = []

    def read_points(model, video, frames, tell):
        seen.extend(frames)
        return {frame: [] for frame in frames}

    matrix = np.array([[94 / 1280, 0, 0], [0, 50 / 720, 0], [0, 0, 1.0]])
    monkeypatch.setattr(upload.court, "read_points", read_points)
    monkeypatch.setattr(upload.court, "fit_court", lambda points: matrix if readable else None)
    found = read_court(None, video, 3, 8, lambda *args: None)
    assert (found is not None) == readable
    assert len(seen) == len(set(seen)) == looked_at


def wait_for(uploads, number):
    for _ in range(200):
        if uploads.known[number]["state"] in ("done", "failed"):
            return uploads.known[number]
        time.sleep(0.01)
    raise AssertionError("the upload never finished")


def test_uploads_run_one_at_a_time_in_order(tmp_path):
    running, most, order = [0], [0], []

    def process(folder, tell):
        running[0] += 1
        most[0] = max(most[0], running[0])
        tell(stage="court", done=1, total=2)
        order.append((folder / "original").read_bytes())
        time.sleep(0.02)
        running[0] -= 1
        return {"seconds": 6.0, "searchable": True}

    uploads = Uploads(tmp_path, process)
    numbers = [uploads.add(f"{n}.mp4", [b"a", str(n).encode()]) for n in range(3)]
    assert [wait_for(uploads, number)["state"] for number in numbers] == ["done"] * 3
    assert most == [1]
    assert order == [b"a0", b"a1", b"a2"]


def test_a_failed_upload_keeps_its_reason_and_the_next_one_still_runs(tmp_path):
    def process(folder, tell):
        content = (folder / "original").read_bytes()
        if content == b"short":
            raise Unusable("too short")
        if content == b"broken":
            raise OSError("disk")
        return {"seconds": 6.0}

    uploads = Uploads(tmp_path, process)
    numbers = [uploads.add("a.mp4", [content]) for content in (b"short", b"broken", b"fine")]
    found = [wait_for(uploads, number) for number in numbers]
    assert [upload.get("problem") for upload in found] == ["too short", STOPPED, None]


def test_uploads_are_remembered_and_unfinished_ones_are_marked(tmp_path):
    for number, state in (("a", "done"), ("b", "working"), ("c", "waiting")):
        (tmp_path / number).mkdir()
        (tmp_path / number / "upload.json").write_text(json.dumps({"id": number, "name": "x.mp4", "state": state}))
    known = Uploads(tmp_path, None).known
    assert known["a"]["state"] == "done"
    assert [known[number].get("problem") for number in "bc"] == [CLOSED, CLOSED]


def test_the_two_models_are_never_in_the_same_program(tmp_path, monkeypatch):
    steps = []

    def run_step(folder, step, every, reach, tell):
        steps.append(step)
        return {"times": {step: 1.0}, step: True}

    monkeypatch.setattr(upload, "run_step", run_step)
    result = process_upload(tmp_path, None)
    assert steps == ["court", "players"]
    assert result["times"].keys() == {"court", "players", "total"}


@needs_ffmpeg
def test_a_real_run_reports_the_problem_in_plain_words(tmp_path):
    write_video(tmp_path / "raw.mp4", 3)
    (tmp_path / "raw.mp4").rename(tmp_path / "original")
    stages = []
    with pytest.raises(Unusable, match="3.0 seconds long"):
        process_upload(tmp_path, lambda stage, done, total: stages.append(stage))
    assert stages == ["clean"]
