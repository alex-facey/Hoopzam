import pytest

from hoopzam.pipeline.track import (
    drop_copies,
    fill_gaps,
    follow_ball,
    is_cut,
    join_paths,
    load_tracks,
    overlap,
    save_tracks,
    split_shots,
    track_clip,
)


def person(x, y=100, label="player", score=0.9):
    return {"box": [x, y, x + 40, y + 100], "label": label, "score": score}


def ball(x, y=50, score=0.8):
    return {"box": [x, y, x + 10, y + 10], "label": "ball", "score": score}


def path(frames, start, speed, label="player"):
    return {"label": label, "points": [{"frame": f, "box": person(start + speed * f)["box"]} for f in frames]}


def shot(balls_by_frame):
    return [{"frame": f, "people": [person(0)], "balls": balls} for f, balls in balls_by_frame.items()]


def test_overlap():
    assert overlap([0, 0, 10, 10], [0, 0, 10, 10]) == 1
    assert overlap([0, 0, 10, 10], [20, 20, 30, 30]) == 0
    assert overlap([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(1 / 3)


def test_same_box_twice_keeps_the_surest_label():
    kept = drop_copies([person(0, label="referee", score=0.5), person(0, score=0.9)])
    assert [row["label"] for row in kept] == ["player"]


def test_two_close_players_are_both_kept():
    assert len(drop_copies([person(0), person(15)])) == 2


def test_cut_when_nobody_lines_up():
    assert is_cut([person(0), person(200), person(400)], [person(800), person(1000)])


def test_no_cut_when_players_move_a_little_or_vanish_for_a_frame():
    before = [person(0), person(200), person(400)]
    assert not is_cut(before, [person(8), person(205), person(390)])
    assert not is_cut(before, [])


def test_split_shots_starts_a_new_shot_at_a_cut():
    frames = [
        {"frame": 0, "boxes": [person(0), person(200)]},
        {"frame": 4, "boxes": []},
        {"frame": 8, "boxes": [person(5), person(205)]},
        {"frame": 12, "boxes": [person(800), person(1000)]},
    ]
    assert [[e["frame"] for e in s] for s in split_shots(frames)] == [[0, 4, 8], [12]]


def test_broken_path_is_joined_where_the_player_was_heading():
    joined = join_paths([path(range(0, 24, 4), 0, 5), path(range(40, 60, 4), 0, 5)], max_gap=90)
    assert len(joined) == 1
    assert joined[0]["points"][-1]["frame"] == 56


def test_three_pieces_become_one_path():
    pieces = [path(range(a, a + 20, 4), 0, 2) for a in (60, 0, 30)]
    joined = join_paths(pieces, max_gap=90)
    assert len(joined) == 1
    frames = [p["frame"] for p in joined[0]["points"]]
    assert frames == sorted(frames)


def test_paths_too_far_too_late_or_with_other_label_stay_apart():
    first = path(range(0, 24, 4), 0, 0)
    assert len(join_paths([first, path(range(40, 60, 4), 500, 0)], max_gap=90)) == 2
    assert len(join_paths([first, path(range(200, 220, 4), 0, 0)], max_gap=90)) == 2
    assert len(join_paths([first, path(range(40, 60, 4), 0, 0, "referee")], max_gap=90)) == 2


def test_short_gap_is_filled_in_a_straight_line():
    points = [{"frame": 0, "box": [0, 0, 10, 10]}, {"frame": 12, "box": [30, 0, 40, 10]}]
    filled = fill_gaps(points, step=4, max_gap=60)
    assert [p["frame"] for p in filled] == [0, 4, 8, 12]
    assert [p["box"][0] for p in filled] == pytest.approx([0, 10, 20, 30])
    assert [p["filled"] for p in filled] == [False, True, True, False]


def test_long_gap_stays_empty():
    points = [{"frame": 0, "box": [0, 0, 10, 10]}, {"frame": 100, "box": [30, 0, 40, 10]}]
    assert len(fill_gaps(points, step=4, max_gap=60)) == 2


def test_ball_path_ignores_a_surer_ball_that_is_impossibly_far():
    followed = follow_ball(shot({0: [ball(0)], 4: [ball(20), ball(1200, score=0.99)], 8: [ball(40)]}), fps=60)
    assert [p["box"][0] for p in followed] == [0, 20, 40]


def test_ball_path_is_empty_without_a_ball():
    assert follow_ball(shot({0: [], 4: []}), fps=60) == []


def test_track_clip_keeps_ids_and_round_trips(tmp_path):
    pytest.importorskip("trackers")
    frames = [{"frame": f, "boxes": [person(f), person(600 - f), ball(f)]} for f in range(0, 80, 4)]
    tracks = track_clip({"fps": 60.0, "step": 4, "frames": frames})
    assert [p["id"] for p in tracks["people"]] == [1, 2]
    assert sorted(round(p["points"][-1]["box"][0]) for p in tracks["people"]) == [76, 524]
    assert len(tracks["ball"]) == 20
    save_tracks(tracks, tmp_path / "game" / "1.json")
    assert load_tracks(tmp_path / "game" / "1.json") == tracks
