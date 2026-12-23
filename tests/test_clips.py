# tests the cleaning with a tiny made up label file and fake video bytes
from pathlib import Path

from hoopzam.core import clips
from hoopzam.core.clips import Play, clean_plays, data_dir, file_hash, is_free_throw, read_labels

GAME = "aaa-vs-bbb-001"

LABELS = """urls;actions;numerosity
aaa-vs-bbb-001/1.mp4;[{'player': '3', 'action': '3PT Shot', 'result': True, 'assisted': False, 'other_player': None, 'color': 'white'}];1
aaa-vs-bbb-001/2.mp4;[{'player': '7', 'action': 'Free Throw', 'result': True, 'assisted': None, 'other_player': None, 'color': 'black'}];1
ccc-vs-ddd-002/1.mp4;[{'player': '9', 'action': 'Rebound', 'result': None, 'assisted': None, 'other_player': None, 'color': 'black'}];1
"""


def make_play(path, *names):
    return Play(path=path, game=GAME, actions=[{"action": name} for name in names])


def write_clip(folder, name, content):
    file = folder / GAME / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(content)


def test_read_labels_keeps_only_one_game(tmp_path):
    labels = tmp_path / "labels.csv"
    labels.write_text(LABELS, encoding="utf-8")
    plays = read_labels(labels, GAME)
    assert [p.path for p in plays] == ["aaa-vs-bbb-001/1.mp4", "aaa-vs-bbb-001/2.mp4"]


def test_read_labels_turns_actions_into_python(tmp_path):
    labels = tmp_path / "labels.csv"
    labels.write_text(LABELS, encoding="utf-8")
    first = read_labels(labels, GAME)[0]
    assert first.actions[0]["action"] == "3PT Shot"
    assert first.actions[0]["result"] is True
    assert first.actions[0]["other_player"] is None


def test_free_throw_only_is_a_free_throw():
    assert is_free_throw(make_play("x", "Free Throw", "Free Throw"))


def test_free_throw_then_rebound_is_a_free_throw():
    assert is_free_throw(make_play("x", "Free Throw", "Rebound"))


def test_and_one_is_not_a_free_throw():
    assert not is_free_throw(make_play("x", "2PT Shot", "Foul", "Free Throw"))


def test_normal_shot_is_not_a_free_throw():
    assert not is_free_throw(make_play("x", "3PT Shot", "Rebound"))


def test_same_bytes_give_same_hash(tmp_path):
    a = tmp_path / "a.mp4"
    b = tmp_path / "b.mp4"
    a.write_bytes(b"same video")
    b.write_bytes(b"same video")
    assert file_hash(a) == file_hash(b)


def test_clean_plays_drops_duplicates_free_throws_and_missing(tmp_path):
    write_clip(tmp_path, "1.mp4", b"play one")
    write_clip(tmp_path, "2.mp4", b"play one")
    write_clip(tmp_path, "3.mp4", b"play two")
    write_clip(tmp_path, "4.mp4", b"free throw")
    plays = [
        make_play(f"{GAME}/1.mp4", "2PT Shot", "Rebound"),
        make_play(f"{GAME}/2.mp4", "Rebound"),
        make_play(f"{GAME}/3.mp4", "3PT Shot"),
        make_play(f"{GAME}/4.mp4", "Free Throw"),
        make_play(f"{GAME}/5.mp4", "Turnover"),
    ]
    kept, dropped = clean_plays(plays, tmp_path)
    assert [p.path for p in kept] == [f"{GAME}/1.mp4", f"{GAME}/3.mp4"]
    assert dropped == {"duplicate": 1, "free throw": 1, "missing file": 1}


def test_data_dir_uses_the_setting(monkeypatch):
    # load_dotenv swaps the real .env loader for a fucntion that does nothing
    monkeypatch.setattr(clips, "load_dotenv", lambda: None)
    monkeypatch.setenv("HOOPZAM_DATA", "D:/somewhere")
    assert data_dir() == Path("D:/somewhere")


def test_data_dir_falls_back_to_data(monkeypatch):
    monkeypatch.setattr(clips, "load_dotenv", lambda: None)
    monkeypatch.delenv("HOOPZAM_DATA", raising=False)
    assert data_dir() == Path("data")
