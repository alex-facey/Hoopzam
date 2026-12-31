import json

import cv2
import numpy as np
import pytest

from hoopzam.api import clip_lengths, create_app, floor_views, game_name, result_tag, tracking_for_page
from hoopzam.core.db import build

SCALE = [[0.1, 0, 0], [0, 0.1, 0], [0, 0, 1]]


def person(number, label="player", team=1):
    points = [{"frame": f, "box": [100 + f, 100, 140 + f, 200], "filled": False} for f in (0, 4, 8)]
    return {"id": number, "label": label, "team": team, "shot": 0, "points": points}


def make_tracks():
    return {
        "fps": 60.0,
        "step": 4,
        "frames": [0, 4, 8],
        "teams": [{"name": "AAA", "colour": "white"}, {"name": "BBB", "colour": "red"}],
        "people": [person(1), person(2, "referee", None)],
        "ball": [{"frame": 0, "box": [10, 20, 30, 40], "filled": True}],
    }


@pytest.fixture
def client(tmp_path):
    library = tmp_path / "library"
    clips = [{"path": f"aaa-vs-bbb-001/{n}.mp4", "game": "aaa-vs-bbb-001", "actions": [{"player": "8", "action": "3PT Shot", "result": True}]} for n in (10, 2)]
    for name in ("positions", "teams", "court"):
        (library / name / "aaa-vs-bbb-001").mkdir(parents=True)
    (library / "plays.json").write_text(json.dumps(clips))
    (library / "times_0.txt").write_text(json.dumps({"clip": "aaa-vs-bbb-001/2.mp4", "seconds": 20, "frames": 90}) + "\n")
    for n in (10, 2):
        positions = {"fps": 60.0, "step": 4, "teams": [], "people": []}
        (library / "positions" / "aaa-vs-bbb-001" / f"{n}.json").write_text(json.dumps(positions))
    (library / "teams" / "aaa-vs-bbb-001" / "2.json").write_text(json.dumps(make_tracks()))
    court = [{"frame": f, "points": [], "matrix": SCALE if f < 8 else None} for f in (0, 4, 8)]
    (library / "court" / "aaa-vs-bbb-001" / "2.json").write_text(json.dumps(court))
    build(library, tmp_path / "library.db")

    video = tmp_path / "clips" / "aaa-vs-bbb-001" / "2.mp4"
    video.parent.mkdir(parents=True)
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 36))
    for shade in range(10):
        writer.write(np.full((36, 64, 3), shade * 20, dtype=np.uint8))
    writer.release()
    (tmp_path / "secret.mp4").write_text("private")

    page = tmp_path / "page"
    page.mkdir()
    (page / "index.html").write_text("the page")
    return create_app(tmp_path, page).test_client()


def test_game_name_comes_from_the_folder():
    assert game_name("bkn-vs-det-0022400861") == "BKN vs DET"


def test_result_tag_prefers_shots_and_drops_repeats():
    miss = {"action": "3PT Shot", "result": 0}
    rebound = {"action": "Rebound", "result": None}
    assert result_tag([miss, rebound, miss, {"action": "2PT Shot", "result": 1}]) == "Missed three, made two"
    assert result_tag([{"action": "Turnover", "result": None}, {"action": "Steal", "result": None}]) == "Turnover, steal"
    assert result_tag([]) == ""


def test_clip_length_counts_every_fourth_frame(tmp_path):
    (tmp_path / "times_0.txt").write_text('{"clip": "a/1.mp4", "frames": 90}\n')
    assert clip_lengths(tmp_path) == {"a/1.mp4": 6.0}


def test_floor_view_turns_feet_back_into_pixels():
    views = floor_views({0: SCALE, 4: None})
    assert list(views) == [0]
    x, y, depth = np.array(views[0]).reshape(3, 3) @ [12.0, 20.0, 1.0]
    assert (x / depth, y / depth) == pytest.approx((120, 200))


def test_tracking_uses_the_feet_and_leaves_out_referees():
    data = tracking_for_page(make_tracks(), {0: SCALE, 4: SCALE, 8: None})
    assert [path["id"] for path in data["people"]] == [1]
    assert data["people"][0]["points"][0] == [0, 120, 200, 40, 12.0, 20.0]
    assert data["people"][0]["points"][2] == [8, 128, 200, 40, None, None]
    assert data["ball"] == [[0, 20, 30, 20, 1]]


def test_clips_are_sorted_by_play_number(client):
    data = client.get("/api/clips.json").json
    assert [clip["number"] for clip in data["clips"]] == [2, 10]
    assert data["clips"][0] == {"id": "aaa-vs-bbb-001/2", "game": "AAA vs BBB", "number": 2, "result": "Made three", "seconds": 6.0}
    assert data["opening"] in {"aaa-vs-bbb-001/2", "aaa-vs-bbb-001/10"}


def test_tracking_route(client):
    assert client.get("/api/tracking/aaa-vs-bbb-001/2.json").json["step"] == 4
    assert client.get("/api/tracking/aaa-vs-bbb-001/10.json").status_code == 404


def test_video_can_be_read_in_parts(client):
    answer = client.get("/api/videos/aaa-vs-bbb-001/2.mp4", headers={"Range": "bytes=0-9"})
    assert answer.status_code == 206
    assert len(answer.data) == 10


def test_picture_is_made_once_and_saved(client, tmp_path):
    answer = client.get("/api/pictures/aaa-vs-bbb-001/2.jpg")
    assert answer.status_code == 200
    assert answer.data[:2] == b"\xff\xd8"
    assert (tmp_path / "pictures" / "aaa-vs-bbb-001" / "2.jpg").exists()


@pytest.mark.parametrize("url", ["/api/videos/secret.mp4", "/api/videos/../secret.mp4", "/api/videos/aaa-vs-bbb-001/99.mp4", "/../secret.mp4", "/library.db"])
def test_only_library_clips_and_page_files_are_served(client, url):
    assert client.get(url).status_code == 404


def test_serves_the_page(client):
    assert client.get("/").data == b"the page"
