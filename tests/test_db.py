import json
from contextlib import closing

from hoopzam.core.db import build, connect, load_play, play_ids

CLIP = {
    "path": "game-a/1.mp4",
    "game": "game-a",
    "actions": [{"player": "8", "action": "3PT Shot", "result": True, "assisted": False, "other_player": None, "color": "black"}],
}


def make_library(folder, clips, frames=50):
    people = [
        {"id": n, "label": "player", "team": 1, "shot": 0, "spots": [{"frame": f, "x": 80.0, "y": 10.0, "filled": False} for f in range(frames)]}
        for n in range(1, 11)
    ]
    positions = {"fps": 10.0, "step": 1, "teams": [{"name": "AAA", "colour": "white"}], "people": people}
    file = folder / "positions" / "game-a" / "1.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps(positions))
    (folder / "plays.json").write_text(json.dumps(clips))


def test_saves_and_loads_a_play(tmp_path):
    make_library(tmp_path, [CLIP])
    counts = build(tmp_path, tmp_path / "library.db")
    assert counts == {"clips": 1, "missing": 0, "without plays": 0, "plays": 1, "rotated": 1}
    with closing(connect(tmp_path / "library.db")) as db:
        play = load_play(db, play_ids(db, "game-a/1.mp4")[0])
    assert (play["path"], play["start_frame"], play["end_frame"], play["rotated"]) == ("game-a/1.mp4", 0, 50, True)
    assert play["labels"][0]["action"] == "3PT Shot"
    assert play["labels"][0]["result"] == 1
    assert play["teams"] == [{"number": 1, "name": "AAA", "colour": "white"}]
    assert len(play["paths"]) == 10
    assert play["paths"][0]["coverage"] == 1.0
    assert play["paths"][0]["spots"][0] == [0, 14.0, 40.0, 0]


def test_building_twice_does_not_double_the_plays(tmp_path):
    make_library(tmp_path, [CLIP])
    build(tmp_path, tmp_path / "library.db")
    build(tmp_path, tmp_path / "library.db")
    with closing(connect(tmp_path / "library.db")) as db:
        assert len(play_ids(db)) == 1


def test_counts_missing_clips_and_clips_without_plays(tmp_path):
    make_library(tmp_path, [CLIP, {**CLIP, "path": "game-a/2.mp4"}], frames=30)
    counts = build(tmp_path, tmp_path / "library.db")
    assert (counts["clips"], counts["missing"], counts["without plays"], counts["plays"]) == (1, 1, 1, 0)


def test_unknown_play_is_none(tmp_path):
    make_library(tmp_path, [CLIP])
    build(tmp_path, tmp_path / "library.db")
    with closing(connect(tmp_path / "library.db")) as db:
        assert load_play(db, 999) is None
