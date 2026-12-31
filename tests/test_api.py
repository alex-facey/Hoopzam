import json
import shutil

import cv2
import numpy as np
import pytest

from hoopzam import api
from hoopzam.api import clip_lengths, create_app, fits, floor_views, game_name, match_for_page, result_tag, tracking_for_page
from hoopzam.core.db import build
from hoopzam.pipeline.upload import Uploads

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


def shot(action, result, color):
    return {"player": "8", "action": action, "result": result, "color": color}


ACTIONS = {
    2: [shot("3PT Shot", True, "white")],
    10: [shot("3PT Shot", False, "white"), shot("2PT Shot", True, "red")],
    11: [shot("Rebound", None, "red")],
    12: [shot("Turnover", None, "red")],
}


def make_positions(n):
    x = {2: 60.0, 10: 66.0, 11: 80.0}.get(n)
    people = [
        {"id": k, "label": "player", "team": 1, "shot": 0, "spots": [{"frame": f, "x": x, "y": 4.0 * k + (k * n / 40), "filled": False} for f in range(0, 320, 4)]}
        for k in range(1, 11)
    ] if x else []
    return {"fps": 60.0, "step": 4, "teams": [{"name": "AAA", "colour": "white"}, {"name": "BBB", "colour": "red"}], "people": people}


@pytest.fixture
def client(tmp_path):
    library = tmp_path / "library"
    clips = [{"path": f"aaa-vs-bbb-001/{n}.mp4", "game": "aaa-vs-bbb-001", "actions": actions} for n, actions in sorted(ACTIONS.items(), reverse=True)]
    for name in ("positions", "teams", "court"):
        (library / name / "aaa-vs-bbb-001").mkdir(parents=True)
    (library / "plays.json").write_text(json.dumps(clips))
    (library / "times_0.txt").write_text(json.dumps({"clip": "aaa-vs-bbb-001/2.mp4", "seconds": 20, "frames": 90}) + "\n")
    for n in ACTIONS:
        (library / "positions" / "aaa-vs-bbb-001" / f"{n}.json").write_text(json.dumps(make_positions(n)))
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
    assert [clip["number"] for clip in data["clips"]] == [2, 10, 11, 12]
    assert data["clips"][0] == {"id": "aaa-vs-bbb-001/2", "game": "AAA vs BBB", "number": 2, "result": "Made three", "seconds": 6.0}
    assert data["opening"] in {f"aaa-vs-bbb-001/{n}" for n in ACTIONS}


def test_filter_choices_come_from_the_library(client):
    data = client.get("/api/clips.json").json
    assert [action["name"] for action in data["filters"]["actions"]] == ["Three-pointer", "Two-pointer", "Rebound", "Turnover"]
    assert [action["shot"] for action in data["filters"]["actions"]] == [True, True, False, False]
    assert data["filters"]["teams"] == ["AAA", "BBB"]
    assert data["searchable"] == 3


def test_all_filters_have_to_fit_the_same_event():
    events = [{"action": "3PT Shot", "result": "missed", "team": "AAA"}, {"action": "2PT Shot", "result": "made", "team": "BBB"}]
    assert fits(events, {})
    assert fits(events, {"action": "2PT Shot", "result": "made", "team": "BBB"})
    assert not fits(events, {"action": "3PT Shot", "result": "made"})
    assert not fits(events, {"result": "made", "team": "AAA"})
    assert not fits([], {"team": "AAA"})


def test_the_five_closest_pairs_are_sent_closest_first():
    pairs = [(n, n + 100, float(10 - n)) for n in range(1, 9)]
    found = {"clip": "g/1.mp4", "score": 6.123, "flipped": True, "query_start": 1.0, "query_end": 6.0, "start": 3.0, "end": 8.0, "pairs": pairs}
    sent = match_for_page(found)
    assert sent["pairs"] == [[8, 108, 2.0], [7, 107, 3.0], [6, 106, 4.0], [5, 105, 5.0], [4, 104, 6.0]]
    assert (sent["clip"], sent["mirrored"], sent["yourStart"], sent["start"], sent["length"]) == ("g/1", True, 1.0, 3.0, 5.0)


def test_matches_are_ranked_and_leave_out_the_searched_clip(client):
    data = client.get("/api/matches/aaa-vs-bbb-001/2.json").json
    assert [match["clip"] for match in data["matches"]] == ["aaa-vs-bbb-001/10", "aaa-vs-bbb-001/11"]
    assert data["matches"][0]["score"] < data["matches"][1]["score"]


def test_filters_reach_past_the_results_on_screen(client, monkeypatch):
    monkeypatch.setattr(api, "RESULTS_SHOWN", 1)
    url = "/api/matches/aaa-vs-bbb-001/2.json"
    assert [match["clip"] for match in client.get(url).json["matches"]] == ["aaa-vs-bbb-001/10"]
    assert [match["clip"] for match in client.get(f"{url}?action=Rebound&team=BBB").json["matches"]] == ["aaa-vs-bbb-001/11"]


def test_filters_that_fit_nothing_give_an_empty_list(client):
    data = client.get("/api/matches/aaa-vs-bbb-001/2.json?action=3PT+Shot&result=made").json
    assert data == {"readable": True, "fitting": 0, "matches": []}


def test_a_play_without_enough_tracking_says_so(client):
    assert client.get("/api/matches/aaa-vs-bbb-001/12.json").json == {"readable": False, "fitting": 0, "matches": []}
    assert client.get("/api/matches/aaa-vs-bbb-001/99.json").status_code == 404


def test_the_same_play_is_only_searched_once(client, monkeypatch):
    searches = []
    monkeypatch.setattr(api, "search_clip", lambda library, clip, top: searches.append(clip) or [])
    for query in ("", "?team=AAA", "?team=BBB"):
        client.get(f"/api/matches/aaa-vs-bbb-001/2.json{query}")
    assert searches == ["aaa-vs-bbb-001/2.mp4"]


def test_accuracy_needs_every_pair_judged(client, tmp_path):
    assert client.get("/api/accuracy.json").status_code == 404
    folder = tmp_path / "evaluate"
    folder.mkdir()
    pairs = [{"query": {"clip": "a"}, "methods": ["Hoopzam", "SigLIP"]}, {"query": {"clip": "a"}, "methods": ["Random"]}]
    (folder / "results.json").write_text(json.dumps({"pairs": pairs}))
    (folder / "answers.json").write_text(json.dumps({"0": True}))
    assert client.get("/api/accuracy.json").status_code == 404
    (folder / "answers.json").write_text(json.dumps({"0": True, "1": False}))
    rows = client.get("/api/accuracy.json").json
    assert rows[0] == {"method": "Hoopzam", "yes": 1, "results": 1, "hits": 1, "plays": 1}
    assert [row["yes"] for row in rows] == [1, 1, 0]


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


def finished_upload(tmp_path, number="0123456789ab", state="done"):
    folder = tmp_path / "uploads" / number
    folder.mkdir(parents=True)
    (folder / "upload.json").write_text(json.dumps({"id": number, "name": "mine.mp4", "state": state, "seconds": 5.3, "searchable": True}))
    (folder / "positions.json").write_text(json.dumps(make_positions(10)))
    (folder / "teams.json").write_text(json.dumps(make_tracks()))
    (folder / "court.json").write_text(json.dumps([{"frame": f, "points": [], "matrix": SCALE} for f in (0, 4, 8)]))
    shutil.copy(tmp_path / "clips" / "aaa-vs-bbb-001" / "2.mp4", folder / "clip.mp4")
    return f"upload/{number}"


def test_an_upload_can_be_played_and_searched(client, tmp_path):
    clip = finished_upload(tmp_path)
    client = create_app(tmp_path, tmp_path / "page").test_client()
    assert client.get(f"/api/tracking/{clip}.json").json["step"] == 4
    assert client.get(f"/api/videos/{clip}.mp4").status_code == 200
    assert client.get(f"/api/pictures/{clip}.jpg").data[:2] == b"\xff\xd8"
    data = client.get(f"/api/matches/{clip}.json").json
    assert data["readable"]
    assert (data["matches"][0]["clip"], data["matches"][0]["score"]) == ("aaa-vs-bbb-001/10", 0.0)
    assert clip not in {one["id"] for one in client.get("/api/clips.json").json["clips"]}


def test_a_part_of_an_upload_can_be_searched(client, tmp_path):
    clip = finished_upload(tmp_path)
    client = create_app(tmp_path, tmp_path / "page").test_client()
    data = client.get(f"/api/matches/{clip}.json?from=0.2&to=5.2").json
    assert {round(match["yourStart"], 1) for match in data["matches"]} == {0.2}
    assert client.get(f"/api/matches/{clip}.json?from=20&to=25").json == {"readable": False, "fitting": 0, "matches": []}
    for part in ("from=3", "from=5&to=2", "from=nan&to=6", "from=-1&to=6", "from=0&to=999"):
        assert client.get(f"/api/matches/{clip}.json?{part}").status_code == 400


def test_an_unfinished_upload_is_not_shown(client, tmp_path):
    clip = finished_upload(tmp_path, state="failed")
    client = create_app(tmp_path, tmp_path / "page").test_client()
    assert client.get("/api/uploads/0123456789ab.json").json["state"] == "failed"
    for url in (f"/api/tracking/{clip}.json", f"/api/videos/{clip}.mp4", f"/api/matches/{clip}.json", "/api/videos/upload/../0123456789ab.mp4"):
        assert client.get(url).status_code == 404


def test_uploading_a_file(client, tmp_path, monkeypatch):
    monkeypatch.setattr(api, "Uploads", lambda folder: Uploads(folder, lambda folder, tell: {"seconds": 6.0, "searchable": True}))
    client = create_app(tmp_path, tmp_path / "page").test_client()
    answer = client.post("/api/uploads", data=b"video bytes", headers={"X-File-Name": "my%20play.mp4"})
    assert answer.status_code == 202
    number = answer.json["id"]
    assert (tmp_path / "uploads" / number / "original").read_bytes() == b"video bytes"
    assert client.get(f"/api/uploads/{number}.json").json["name"] == "my play.mp4"


def test_uploads_need_a_name_and_a_sensible_size(client, monkeypatch):
    assert client.post("/api/uploads", data=b"video").status_code == 400
    assert client.post("/api/uploads", data=b"", headers={"X-File-Name": "a.mp4"}).status_code == 400
    monkeypatch.setattr(api, "BIGGEST_UPLOAD", 3)
    assert client.post("/api/uploads", data=b"video", headers={"X-File-Name": "a.mp4"}).status_code == 413
    assert client.get("/api/uploads/nothing.json").status_code == 404
