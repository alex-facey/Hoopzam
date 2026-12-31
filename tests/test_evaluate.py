# checks the tests rules on small made up plays
# a bug here would give a wrong score that still looks normal
import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import numpy as np
import pytest

from hoopzam.checks.evaluate import (
    PAGE, features_file, footage_copies, make_pairs, make_server, make_table, pair_file, pick_plays, piece_features,
    piece_frames, report, save_results, search_all, tally, top_pieces,
)
from hoopzam.core import match
from hoopzam.core.search import make_library, search


def piece(clip, x=10.0, start=0):
    paths = [
        {"id": n, "team": 1, "coverage": 1.0, "spots": [[frame, x + 0.1 * (frame - start), 4.0 + 4 * n, 0] for frame in range(start, start + 50)]}
        for n in range(10)
    ]
    return {"clip": clip, "fps": 10.0, "start_frame": start, "end_frame": start + 50, "paths": paths}


def spread_library():
    clips = [f"{game}/{n}.mp4" for game in ("game-a", "game-b") for n in range(6)]
    return make_library([piece(clip, 5.0 + 6 * i, start) for i, clip in enumerate(clips) for start in (0, 10)])


def side(clip):
    return {"clip": clip, "start": 0.0, "end": 5.0}


def test_picks_the_same_number_from_each_game_and_none_left_out():
    pieces = [piece(f"{game}/{n}.mp4", start=start) for game in ("a", "b") for n in range(8) for start in (0, 10)]
    left_out = {"a/0.mp4", "a/1.mp4", "b/7.mp4"}
    picked = [pieces[i]["clip"] for i in pick_plays(pieces, left_out, np.random.default_rng(1))]
    assert len(set(picked)) == 10
    assert sum(clip.startswith("a/") for clip in picked) == 5
    assert not left_out & set(picked)


def test_the_same_seed_picks_the_same_pieces():
    pieces = [piece(f"a/{n}.mp4", start=start) for n in range(8) for start in (0, 10)]
    first, second = (pick_plays(pieces, set(), np.random.default_rng(3)) for _ in range(2))
    assert first == second


def test_frames_are_spread_over_the_piece():
    assert piece_frames({"start_frame": 100, "end_frame": 400}) == [130, 190, 250, 310, 370]


def test_each_clip_shows_once_and_blocked_clips_never():
    pieces = [{"clip": clip} for clip in ("a", "b", "b", "c", "d")]
    assert top_pieces(np.array([0, 3, 1, 2, 4]), pieces, {"a"}) == [2, 3, 4]


def test_ranking_agrees_with_the_real_search():
    library = spread_library()
    query = library["pieces"][0]
    blocked = footage_copies(library, query)
    mine = top_pieces(match.compare(library["grids"][0], library["grids"])[0], library["pieces"], blocked)
    real = search([query], library, top=3, exclude=query["clip"])
    assert [(library["pieces"][i]["clip"], library["pieces"][i]["start_frame"] / 10) for i in mine] == [(found["clip"], found["start"]) for found in real]


def test_copies_are_blocked_for_every_method():
    pieces = [piece("a/1.mp4", 10.0), piece("a/2.mp4", 11.0)] + [piece(f"b/{n}.mp4", 11.0 + 5 * n) for n in range(5)]
    library = make_library(pieces)
    assert footage_copies(library, pieces[0]) == {"a/1.mp4", "a/2.mp4"}
    features = np.ones((len(pieces), 4)) / 2
    for seed in range(5):
        play = search_all(library, features, [0], np.random.default_rng(seed))[0]
        assert all(len(found) == 3 and not {0, 1} & set(found) for found in play["results"].values())


def test_piece_features_average_the_right_frames(tmp_path):
    one = piece("a/1.mp4")
    file = features_file(tmp_path, "a/1.mp4")
    file.parent.mkdir()
    frames = piece_frames(one)
    np.savez(file, frames=[*frames, 999], features=[[2.0, 0.0]] * 5 + [[0.0, 9.0]])
    assert piece_features([one], tmp_path) == pytest.approx(np.array([[1.0, 0.0]]))


def test_a_piece_two_methods_return_is_judged_once():
    plays = [
        {"piece": 0, "results": {"Hoopzam": [5, 6, 7], "SigLIP": [5, 8, 9], "Random": [1, 2, 3]}},
        {"piece": 4, "results": {"Hoopzam": [5, 6, 7], "SigLIP": [1, 8, 9], "Random": [10, 2, 3]}},
    ]
    pairs = make_pairs(plays, np.random.default_rng(0))
    assert [pair["query"] for pair in pairs] == [0] * 8 + [4] * 9
    assert next(pair for pair in pairs if pair["result"] == 5)["methods"] == ["Hoopzam", "SigLIP"]


def test_a_shared_yes_counts_for_both_methods():
    pairs = [
        {"query": side("a"), "result": side("x"), "methods": ["Hoopzam", "SigLIP"]},
        {"query": side("a"), "result": side("y"), "methods": ["Hoopzam"]},
        {"query": side("b"), "result": side("z"), "methods": ["Random"]},
    ]
    counts = tally(pairs, {"0": True, "1": True, "2": False})
    assert (counts["Hoopzam"]["yes"], counts["Hoopzam"]["results"], counts["Hoopzam"]["hits"]) == (2, 2, 1)
    assert (counts["SigLIP"]["yes"], counts["SigLIP"]["hits"]) == (1, 1)
    assert (counts["Random"]["yes"], counts["Random"]["hits"], counts["Random"]["plays"]) == (0, 0, 1)
    assert "| Hoopzam | 2 of 2 | 1 of 1 |" in make_table(counts)


def saved_folder(tmp_path):
    pairs = [{"query": side("a"), "result": side("x"), "methods": ["Hoopzam"]}, {"query": side("a"), "result": side("y"), "methods": ["Random"]}]
    (tmp_path / "results.json").write_text(json.dumps({"pairs": pairs}))
    return tmp_path


def test_results_stay_hidden_until_everything_is_judged(tmp_path):
    folder = saved_folder(tmp_path)
    (folder / "answers.json").write_text(json.dumps({"0": True}))
    with pytest.raises(SystemExit, match="1 of 2"):
        report(folder)


def test_saved_results_are_never_replaced(tmp_path):
    folder = saved_folder(tmp_path)
    before = (folder / "results.json").read_text()
    with pytest.raises(SystemExit, match="already exists"):
        save_results(tmp_path, folder)
    assert (folder / "results.json").read_text() == before


@pytest.fixture
def page(tmp_path):
    pair_file(tmp_path, 0).parent.mkdir()
    pair_file(tmp_path, 0).write_bytes(b"video")
    server = make_server(2, tmp_path, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", tmp_path
    server.shutdown()
    server.server_close()


def send(address, body):
    return urlopen(Request(f"{address}/answer", json.dumps(body).encode(), method="POST"))


def test_every_answer_is_saved_right_away_and_can_be_changed(page):
    address, folder = page
    send(address, {"pair": 0, "same": True})
    assert json.loads((folder / "answers.json").read_text()) == {"0": True}
    send(address, {"pair": 0, "same": False})
    assert json.load(urlopen(f"{address}/state")) == {"total": 2, "answers": {"0": False}}


@pytest.mark.parametrize("body", [{"pair": 2, "same": True}, {"pair": 0, "same": "yes"}, {"pair": True, "same": True}, {}, []])
def test_bad_answers_are_refused(page, body):
    with pytest.raises(HTTPError, match="400"):
        send(page[0], body)
    assert not (page[1] / "answers.json").exists()


def test_the_page_never_gives_the_method_away(page):
    address, _ = page
    assert urlopen(f"{address}/pair/0").read() == b"video"
    for word in ("siglip", "random", "mirror", "score", "hoopzam:", ".mp4", "feet"):
        assert word not in PAGE.lower()
    with pytest.raises(HTTPError, match="404"):
        urlopen(f"{address}/results.json")
