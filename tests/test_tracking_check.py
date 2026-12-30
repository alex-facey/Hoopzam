import numpy as np
import pytest

from hoopzam.checks.tracking_check import (
    best_stretch, broken_paths, court_errors, found_share, hide_everyone, is_readable, list_questions,
    load_answers, players_at, readable_label, save_answers, spot_feet, summary, team_crowds, verdict, zoom,
)

TENTH = [[0.1, 0, 0], [0, 0.1, 0], [0, 0, 1]]


def picture(*spots):
    return {"game": "a", "clip": "1", "frame": 0, "group": "main", "half": False, "fast": False, "spots": list(spots)}


def path(id, *frames, box=(600, 300, 640, 400), label="player"):
    return {"id": id, "label": label, "shot": 0, "points": [{"frame": f, "box": list(box), "filled": False} for f in frames]}


def test_spots_on_the_other_end_are_mirrored():
    assert spot_feet("L far elbow") == (19, 17)
    assert spot_feet("R far elbow") == (75, 17)
    assert spot_feet("L far half") == (47, 0)


def test_each_picture_asks_its_spots_then_the_count():
    questions = list_questions([picture("L far elbow"), picture("R near elbow")])
    assert questions == [(0, "L far elbow"), (0, "count"), (1, "R near elbow"), (1, "count")]


def test_error_is_the_distance_in_feet():
    rows = court_errors(picture("L far elbow", "L near elbow"), [[190, 170], [220, 370]], TENTH)
    assert [r["error"] for r in rows] == pytest.approx([0, 5])


def test_skipped_spots_are_left_out_and_unread_courts_are_counted():
    rows = court_errors(picture("L far elbow", "L near elbow"), [None, [190, 330]], None)
    assert [(r["spot"], r["error"]) for r in rows] == [("L near elbow", None)]
    assert summary(rows + [{"error": 2.0}]) .endswith("(1 clicks, 1 more on frames the app couldn't read)")


def test_only_players_in_that_frame_are_counted():
    people = [
        {"label": "player", "spots": [{"frame": 0}, {"frame": 4}]},
        {"label": "player", "spots": [{"frame": 4}]},
        {"label": "referee", "spots": [{"frame": 0}]},
    ]
    assert players_at(people, 0) == 1


def test_extra_players_in_one_picture_dont_hide_missing_ones_in_another():
    assert found_share([{"seen": 10, "app": 12}, {"seen": 10, "app": 6}]) == pytest.approx(0.8)


def test_readable_needs_five_good_seconds():
    good = {f: TENTH for f in range(0, 400, 4)}
    assert is_readable(good, 60, 4)
    assert not is_readable({f: (None if f % 8 else TENTH) for f in good}, 60, 4)
    assert best_stretch({0: TENTH}, 60, 4) == 0


def test_a_clip_under_five_seconds_is_too_short_to_judge():
    assert readable_label({f: TENTH for f in range(0, 131, 2)}, 30, 2) == "too short to judge"
    assert readable_label({f: TENTH for f in range(0, 154, 2)}, 30, 2) == "readable"
    assert readable_label({f: None for f in range(0, 154, 2)}, 30, 2) == "NOT readable"


def test_a_path_that_stops_in_the_middle_is_broken():
    whole, stops = path(1, *range(0, 200, 4)), path(2, *range(0, 100, 4))
    tracks = {"step": 4, "people": [whole, stops]}
    assert broken_paths(tracks, [{"id": 1}, {"id": 2}]) == (1, 2)


def test_leaving_the_picture_is_not_a_broken_path():
    whole, leaves = path(1, *range(0, 200, 4)), path(2, *range(0, 100, 4), box=(0, 300, 40, 400))
    tracks = {"step": 4, "people": [whole, leaves, path(3, 0, 4), path(4, 0, 4, label="referee")]}
    assert broken_paths(tracks, [{"id": 1}, {"id": 2}, {"id": 4}]) == (0, 2)


def test_go_needs_all_three_limits():
    assert verdict(2.0, 0.85, 14) == "GO"
    assert verdict(2.1, 0.95, 20) == "NO GO"
    assert verdict(1.0, 0.84, 20) == "NO GO"
    assert verdict(1.0, 0.95, 13) == "NO GO"


def test_answers_survive_closing_the_tool(tmp_path):
    file = tmp_path / "answers.json"
    assert load_answers(file) == []
    save_answers([[1.5, 2.0], None, 9], file)
    assert load_answers(file) == [[1.5, 2.0], None, 9]


def test_zoom_works_at_the_edge_of_the_picture():
    assert zoom(np.zeros((720, 1280, 3), np.uint8), 0, 719).shape == (352, 352, 3)


def hidden(*places):
    people = [{**path(i, *range(0, 200, 4), box=(x, 300, x + 40, 400)), "team": team} for i, (x, team) in enumerate(places)]
    return {"fps": 60.0, "step": 4, "frames": list(range(0, 200, 4)), "people": people}


def test_hidden_players_who_are_far_apart_are_joined_right():
    courts = {frame: TENTH for frame in range(0, 200, 4)}
    assert hide_everyone(hidden((100, 1), (800, 1), (110, 2)), courts, 80, 0.5) == (3, 0, 0)


def test_hidden_teammates_side_by_side_are_left_broken():
    courts = {frame: TENTH for frame in range(0, 200, 4)}
    assert hide_everyone(hidden((100, 1), (110, 1)), courts, 80, 0.5) == (0, 0, 2)


def test_six_players_in_one_team_is_counted():
    crowded, checked = team_crowds(hidden(*[(100 * i, 1) for i in range(6)]))
    assert (crowded, checked) == (50, 100)
