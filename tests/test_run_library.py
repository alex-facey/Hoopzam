import json
import time
import zipfile

import pytest

from hoopzam.pipeline import run_library
from hoopzam.pipeline.run_library import (
    STAGES,
    compare,
    done_clips,
    estimate_hours,
    failed_clips,
    find_checkpoint,
    is_done,
    pack,
    restore,
    result_file,
    run_clips,
    run_workers,
    summarize,
    wanted_clips,
)

CLIPS = ["game-a/1.mp4", "game-a/2.mp4", "game-a/3.mp4"]


def finish(results, clip, x=10.0):
    contents = {
        "boxes": {"frames": [{"frame": 0, "boxes": [{}, {}]}, {"frame": 4, "boxes": [{}]}]},
        "court": [{"frame": 0, "matrix": [[1]]}, {"frame": 4, "matrix": None}],
        "tracks": {},
        "teams": {"teams": [{"colour": "white"}, {"colour": "red"}], "people": [{"label": "player"}, {"label": "referee"}]},
        "positions": {"people": [{"label": "player", "spots": [{"frame": 0, "x": x, "y": 20.0}, {"frame": 4, "x": x + 1, "y": 20.0}]}]},
    }
    for stage in STAGES:
        file = result_file(results, stage, clip)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(contents[stage]))


def test_a_clip_is_done_only_once_its_positions_are_saved(tmp_path):
    result_file(tmp_path, "boxes", CLIPS[0]).parent.mkdir(parents=True)
    result_file(tmp_path, "boxes", CLIPS[0]).write_text("{}")
    assert not is_done(tmp_path, CLIPS[0])
    finish(tmp_path, CLIPS[0])
    assert is_done(tmp_path, CLIPS[0])
    assert done_clips(tmp_path) == [CLIPS[0]]


def test_done_clips_are_skipped(tmp_path):
    finish(tmp_path, CLIPS[0])
    seen = []

    def process(clip):
        seen.append(clip)
        return 10

    run_clips(CLIPS, process, tmp_path, 0, time.time() + 1000)
    assert seen == CLIPS[1:]


def test_a_failing_clip_is_logged_and_the_rest_still_run(tmp_path):
    def process(clip):
        if clip == CLIPS[1]:
            raise ValueError("broken video")
        finish(tmp_path, clip)
        return 10

    run_clips(CLIPS, process, tmp_path, 0, time.time() + 1000)
    assert done_clips(tmp_path) == [CLIPS[0], CLIPS[2]]
    assert failed_clips(tmp_path) == {CLIPS[1]}


def test_no_clip_is_started_without_time_to_finish_it(tmp_path):
    now = [0.0]
    seen = []

    def process(clip):
        seen.append(clip)
        now[0] += 60
        return 10

    run_clips(CLIPS, process, tmp_path, 0, 100, clock=lambda: now[0])
    assert seen == CLIPS[:1]


def test_the_zip_only_holds_finished_clips_and_never_twice(tmp_path):
    results, archive = tmp_path / "results", tmp_path / "out" / "results.zip"
    finish(results, CLIPS[0])
    result_file(results, "boxes", CLIPS[1]).write_text("{}")
    pack(results, archive)
    pack(results, archive)
    with zipfile.ZipFile(archive) as saved:
        assert sorted(saved.namelist()) == sorted(f"{stage}/game-a/1.json" for stage in STAGES)


def test_a_new_run_picks_up_an_old_runs_zip(tmp_path):
    old, previous, new = tmp_path / "old", tmp_path / "input" / "last-run", tmp_path / "new"
    finish(old, CLIPS[0])
    pack(old, previous / "results.zip")
    restore(tmp_path / "input", new)
    assert done_clips(new) == [CLIPS[0]]


class Finished:
    def __init__(self, code):
        self.code = code

    def poll(self):
        return self.code


def test_a_crashed_worker_is_restarted_and_its_clip_marked_failed(tmp_path):
    started = []

    def start(args, worker, workers, gpus):
        started.append(worker)
        if len(started) == 1:
            (tmp_path / "current_0").write_text(CLIPS[0])
            return Finished(-11)
        return Finished(0)

    class Args:
        deadline = time.time() + 1000

    run_workers(Args, tmp_path, tmp_path / "results.zip", 1, 0, start=start, wait=0)
    assert started == [0, 0]
    assert failed_clips(tmp_path) == {CLIPS[0]}


def test_the_model_is_found_wherever_kaggle_puts_it(tmp_path):
    folder = tmp_path / "some-notebook" / "data" / "models"
    for name in ("detector", "detector_test"):
        (folder / name).mkdir(parents=True)
        (folder / name / "checkpoint_best_total.pth").write_text("x")
    assert find_checkpoint(tmp_path, "detector") == folder / "detector" / "checkpoint_best_total.pth"
    with pytest.raises(SystemExit):
        find_checkpoint(tmp_path, "court")


def test_free_throws_are_not_downloaded(tmp_path):
    labels = tmp_path / "labels.csv"
    labels.write_text(
        "urls;actions\n"
        "game-a/1.mp4;[{'action': 'Free Throw'}]\n"
        "game-a/2.mp4;[{'action': '2 Points'}]\n"
        "game-b/3.mp4;[{'action': '2 Points'}]\n"
    )
    assert wanted_clips(labels, ["game-a"]) == ["game-a/2.mp4"]


def test_matching_results_pass_and_shifted_positions_fail(tmp_path):
    finish(tmp_path / "laptop", CLIPS[0])
    expected = summarize(tmp_path / "laptop", CLIPS[0])
    finish(tmp_path / "close", CLIPS[0], x=10.3)
    finish(tmp_path / "far", CLIPS[0], x=15.0)
    assert compare(expected, tmp_path / "close", CLIPS[0])[0] == []
    assert compare(expected, tmp_path / "far", CLIPS[0])[0] == ["spots"]


def test_two_gpus_halve_the_processing_time(monkeypatch):
    monkeypatch.setattr(run_library, "AVERAGE_FRAMES", 100)
    assert estimate_hours(360, 0.1, 1, 0) == pytest.approx(1.0)
    assert estimate_hours(360, 0.1, 2, 0) == pytest.approx(0.5)
