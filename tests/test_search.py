from hoopzam.core.search import cut_queries, make_library, part_frames, rank_of, search, search_clip, self_test, split_clips


def piece(clip, x, start=0, players=10):
    paths = [
        {"id": n, "team": 1, "coverage": 1.0, "spots": [[frame, x + 0.1 * frame, 4.0 + 4 * n, 0] for frame in range(start, start + 50)]}
        for n in range(players)
    ]
    return {"clip": clip, "fps": 10.0, "start_frame": start, "end_frame": start + 50, "paths": paths}


LIBRARY = make_library([
    piece("game-a/1.mp4", 10.0),
    piece("game-a/2.mp4", 40.0),
    piece("game-a/2.mp4", 16.0, start=10),
    piece("game-b/3.mp4", 30.0),
])


def test_a_clip_is_left_out_of_its_own_results():
    assert "game-a/1.mp4" not in [found["clip"] for found in search_clip(LIBRARY, "game-a/1.mp4")]


def test_the_same_footage_under_another_name_is_left_out():
    library = make_library([piece("game-a/1.mp4", 10.0), piece("game-a/2.mp4", 11.0), piece("game-b/3.mp4", 11.0)])
    assert [found["clip"] for found in search_clip(library, "game-a/1.mp4")] == ["game-b/3.mp4"]


def test_each_clip_appears_once_with_its_best_piece():
    results = search_clip(LIBRARY, "game-a/1.mp4")
    assert [found["clip"] for found in results] == ["game-a/2.mp4", "game-b/3.mp4"]
    assert (results[0]["start"], results[0]["end"]) == (1.0, 6.0)
    assert (results[0]["query_start"], results[0]["query_end"]) == (0.0, 5.0)
    assert len(results[0]["pairs"]) == 10


def test_every_piece_of_the_searched_clip_is_tried():
    results = search([piece("new", 80.0), piece("new", 30.0, start=20)], LIBRARY, top=1)
    assert results[0]["clip"] == "game-b/3.mp4"
    assert results[0]["query_start"] == 2.0


def test_no_pieces_gives_no_results():
    assert search([], LIBRARY) == []


def test_rank_counts_each_clip_once():
    assert rank_of("c", [1.0, 1.5, 3.0], ["a", "a", "c"]) == 2


def test_tuning_and_test_clips_never_overlap():
    clips = [f"g/{n}.mp4" for n in range(350)]
    tuning, test = split_clips(clips, scoring_only=clips[:20])
    assert (len(tuning), len(test)) == (100, 200)
    assert not set(tuning) & set(test)
    assert not set(clips[:20]) & set(tuning + test)


def test_a_lightly_blurred_play_finds_itself():
    got = self_test(LIBRARY, ["game-a/1.mp4", "game-b/3.mp4"], feet=1.0)
    assert got["top1"] == 1.0
    assert got["random_top1"] == 1 / 3


def test_a_chosen_part_is_never_shorter_than_5_seconds():
    positions = {"fps": 60.0, "step": 4}
    assert part_frames(positions, 1.0, 9.0) == (60, 540)
    assert part_frames(positions, 2.03, 7.03) == (120, 420)
    assert part_frames(positions, 2.0, 3.0) == (120, 420)


def test_a_new_clip_is_cut_and_finds_the_same_movement():
    people = [
        {"id": n, "label": "player", "team": 1, "shot": 0, "spots": [{"frame": f, "x": 10.0 + 0.1 * f, "y": 4.0 + 4 * n, "filled": False} for f in range(70)]}
        for n in range(10)
    ]
    queries = cut_queries({"fps": 10.0, "step": 1, "teams": [], "people": people}, "upload/a")
    assert [query["start_frame"] for query in queries] == [0, 10, 20]
    best = search(queries, LIBRARY)[0]
    assert (best["clip"], round(best["score"], 3)) == ("game-a/1.mp4", 0.0)
