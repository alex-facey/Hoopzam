import cv2
import numpy as np
import pytest

from hoopzam.pipeline.court import COURT_POINTS, LENGTH, WIDTH, convert, fit_court, frames_to_read, load_court, map_clip, save_court, smooth_fits


def camera(pan=0.0):
    corners = np.array([[0, 0], [47, 0], [47, 50], [0, 50]], dtype=np.float32)
    pixels = np.array([[300, 220], [1150, 220], [1500, 700], [-100, 700]], dtype=np.float32) + [pan, 0]
    return cv2.getPerspectiveTransform(corners, pixels.astype(np.float32))


def seen_points(pan=0.0, noise=0.0, seed=0):
    spots = convert(camera(pan), COURT_POINTS[:18]) + np.random.default_rng(seed).normal(0, noise, (18, 2))
    return [{"id": i, "spot": list(spot), "score": 0.9} for i, spot in enumerate(spots)]


def error(matrix, pan=0.0):
    court = np.array([[10, 10], [25, 40], [35, 25]], dtype=float)
    return np.linalg.norm(convert(matrix, convert(camera(pan), court)) - court, axis=1).max()


def test_court_points_mirror_each_other():
    assert len(COURT_POINTS) == 33
    mirrored = {(LENGTH - x, y) for x, y in COURT_POINTS}
    assert mirrored == {(x, y) for x, y in COURT_POINTS}
    assert {(x, WIDTH - y) for x, y in COURT_POINTS} == {(x, y) for x, y in COURT_POINTS}


def test_fit_finds_the_real_spots():
    assert error(fit_court(seen_points())) < 0.01


def test_fit_ignores_wrong_points():
    points = seen_points()
    points[3]["spot"] = [900, 100]
    points[9]["spot"] = [20, 20]
    assert error(fit_court(points)) < 0.01


def test_fit_leaves_out_the_spot_under_the_basket():
    points = seen_points(noise=1)
    before = fit_court(points)
    points[6]["spot"][0] += 15
    assert np.allclose(fit_court(points), before)


def test_fit_gives_up_without_enough_sure_points():
    points = seen_points()
    assert fit_court(points[:4]) is None
    assert fit_court([{**p, "score": 0.2} for p in points]) is None
    assert fit_court([]) is None


def test_fit_gives_up_when_all_points_are_on_one_line():
    assert fit_court(seen_points()[:6]) is None


def test_smoothing_lowers_the_error_while_the_camera_pans():
    frames = list(range(0, 120, 4))
    fits = [fit_court(seen_points(pan=f, noise=4, seed=f), max_error=3) for f in frames]
    smoothed = smooth_fits(frames, fits)
    before = np.mean([error(m, f) for f, m in zip(frames, fits) if m is not None])
    after = np.mean([error(m, f) for f, m in zip(frames, smoothed) if m is not None])
    assert after < before * 0.8


def test_smoothing_keeps_up_when_the_camera_speeds_up():
    frames = list(range(0, 80, 4))
    pans = [0.1 * f ** 2 for f in frames]
    smoothed = smooth_fits(frames, [fit_court(seen_points(pan=p)) for p in pans])
    assert max(error(m, p) for m, p in zip(smoothed, pans)) < 0.1


def test_one_unreadable_frame_is_filled_but_a_long_stretch_is_not():
    frames = list(range(0, 160, 4))
    fits = [fit_court(seen_points(pan=f)) for f in frames]
    fits[5] = None
    fits[15:35] = [None] * 20
    smoothed = smooth_fits(frames, fits)
    assert error(smoothed[5], frames[5]) < 0.1
    assert smoothed[25] is None


def test_map_save_and_load(tmp_path):
    boxes = {"frames": [{"frame": f, "boxes": []} for f in range(0, 40, 4)]}
    found = {f: seen_points(pan=f) for f in range(0, 40, 4)}
    courts = map_clip(found, boxes)
    save_court(found, courts, tmp_path / "game" / "1.json")
    _, loaded = load_court(tmp_path / "game" / "1.json")
    assert error(loaded[20], 20) == pytest.approx(0, abs=0.1)


def test_reading_fewer_frames_keeps_the_first_and_last():
    assert frames_to_read([0, 4, 8, 12, 16, 20], 3) == [0, 12, 20]
    assert frames_to_read([0, 4, 8], 1) == [0, 4, 8]
    assert frames_to_read([], 3) == []


def test_skipped_frames_are_filled_in_while_the_camera_pans():
    people = [{"box": [100.0 * n, 100, 100.0 * n + 60, 250], "label": "player", "score": 0.9} for n in range(5)]
    frames = list(range(0, 120, 4))
    boxes = {"fps": 60.0, "step": 4, "frames": [{"frame": f, "boxes": people} for f in frames]}
    found = {f: seen_points(pan=0.5 * f) for f in frames_to_read(frames, 3)}
    courts = map_clip(found, boxes, reach=8)
    assert all(courts[f] is not None for f in frames)
    assert max(error(courts[f], pan=0.5 * f) for f in frames) < 0.1
