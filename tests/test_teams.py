import cv2
import numpy as np
import pytest

from hoopzam.pipeline.teams import (
    choose_joins,
    cut_at_colour_changes,
    cut_at_jumps,
    game_colours,
    join_pieces,
    name_teams,
    pick_team,
    read_jerseys,
    same_colour_runs,
    split_teams,
    two_colours,
    vote,
)

WHITE, BLACK, BLUE, FLOOR = [185, 138, 134], [50, 138, 130], [90, 150, 70], [196, 141, 147]
CENTRES = np.array([WHITE, BLACK], dtype=float)
COURTS = {frame: [[0.1, 0, 0], [0, 0.1, 0], [0, 0, 1]] for frame in range(0, 1000, 4)}


def box(x, y=100):
    return [x - 20, y - 100, x + 20, y]


def path(frames, x=300, speed=0.0, path_id=1, team=1, y=100, label="player"):
    points = [{"frame": f, "box": box(x + speed * f, y), "filled": False} for f in frames]
    return {"id": path_id, "label": label, "shot": 0, "team": team, "points": points}


def shirt(*parts):
    return np.array([colour for colour, count in parts for _ in range(count)], dtype=float)


def votes(text):
    return [(4 * i, int(side)) for i, side in enumerate(text)]


def test_two_colours_finds_both_jerseys():
    centres = two_colours([[WHITE] * 10, [BLACK] * 10, [WHITE] * 8])
    assert sorted(centres[:, 0]) == [50, 185]


def test_one_player_is_not_enough_for_two_teams():
    assert two_colours([[WHITE] * 10]) is None


def test_vote_goes_to_the_closest_jersey():
    assert vote(shirt((WHITE, 20)), CENTRES) == 0
    assert vote(shirt((BLACK, 20)), CENTRES) == 1


def test_no_vote_when_the_picture_is_half_and_half():
    assert vote(shirt((WHITE, 10), (BLACK, 10)), CENTRES) is None


def test_background_does_not_vote():
    assert vote(shirt((BLACK, 8), (FLOOR, 12)), CENTRES, np.array(FLOOR)) == 1
    assert vote(shirt((WHITE, 8), (BLUE, 12)), CENTRES) == 0
    assert vote(shirt((WHITE, 2), (BLUE, 18)), CENTRES) is None


def test_a_few_wrong_votes_do_not_change_the_jersey():
    assert len(same_colour_runs(votes("000001100000"))) == 1


def test_a_lasting_change_splits_the_path():
    runs = same_colour_runs(votes("00000000" + "11111111"))
    assert [(r["side"], r["first"], r["last"]) for r in runs] == [(0, 0, 28), (1, 32, 60)]
    pieces = cut_at_colour_changes(path(range(0, 64, 4)), votes("00000000" + "11111111"))
    assert [(p["points"][0]["frame"], p["points"][-1]["frame"]) for p in pieces] == [(0, 28), (32, 60)]


def test_path_without_votes_stays_whole():
    assert len(cut_at_colour_changes(path(range(0, 40, 4)), [])) == 1


def test_team_is_the_majority():
    points = path(range(0, 40, 4))["points"]
    assert pick_team(votes("1111111110"), points) == 2
    assert pick_team(votes("0101010101"), points) is None
    assert pick_team(votes("11"), points) is None


def test_impossible_jump_is_cut_and_a_normal_gap_is_not():
    start = path(range(0, 40, 4))["points"]
    near, far = path(range(60, 100, 4), x=320)["points"], path(range(60, 100, 4), x=600)["points"]
    assert len(cut_at_jumps(path([]) | {"points": start + near}, COURTS, 60, 4)) == 1
    assert len(cut_at_jumps(path([]) | {"points": start + far}, COURTS, 60, 4)) == 2


def test_same_team_and_close_is_joined():
    pieces = [path(range(0, 40, 4)), path(range(60, 100, 4), x=310, path_id=2)]
    assert choose_joins(pieces, COURTS, 60) == {0: 1}


@pytest.mark.parametrize("second", [
    path(range(60, 100, 4), team=2),
    path(range(60, 100, 4), team=None),
    path(range(60, 100, 4), x=700),
    path(range(200, 240, 4)),
])
def test_other_team_no_team_too_far_or_too_late_stays_broken(second):
    assert choose_joins([path(range(0, 40, 4)), second], COURTS, 60) == {}


def test_two_possible_teammates_means_no_join():
    pieces = [path(range(0, 40, 4)), path(range(60, 100, 4), x=310), path(range(60, 100, 4), x=280)]
    assert choose_joins(pieces, COURTS, 60) == {}


def test_no_join_when_the_court_was_not_read():
    pieces = [path(range(0, 40, 4)), path(range(60, 100, 4), x=310)]
    assert choose_joins(pieces, {}, 60) == {}


def test_small_overlap_is_joined_without_double_frames():
    pieces = [path(range(0, 44, 4)), path(range(36, 100, 4), path_id=2)]
    joined = join_pieces(pieces, choose_joins(pieces, COURTS, 60))
    frames = [point["frame"] for point in joined[0]["points"]]
    assert len(joined) == 1
    assert frames == list(range(0, 100, 4))
    assert joined[0]["joins"] == [[32, 36]]


def test_teams_get_the_names_of_the_game_in_order():
    colours = {"BKN": "white", "DET": "black"}
    for centres in (CENTRES, CENTRES[::-1]):
        ordered, teams = name_teams(centres, colours)
        assert teams == [{"name": "BKN", "colour": "white"}, {"name": "DET", "colour": "black"}]
        assert ordered[0][0] > ordered[1][0]


def test_unknown_game_has_colours_but_no_names():
    _, teams = name_teams(CENTRES)
    assert [team["name"] for team in teams] == [None, None]
    assert [team["colour"] for team in teams] == ["white", "black"]


def test_game_colours_come_from_the_label_file(tmp_path):
    (tmp_path / "bkn-vs-det-1_color.json").write_text('{"1": "white", "2": "black"}')
    assert game_colours(tmp_path, "bkn-vs-det-1") == {"BKN": "white", "DET": "black"}
    assert game_colours(tmp_path, "outside_ready") is None


def test_swapped_players_are_put_back_and_referees_left_out():
    first = path(range(0, 160, 4), path_id=1, x=300)
    second = path(range(0, 160, 4), path_id=2, x=320)
    referee = path(range(0, 160, 4), path_id=3, x=600, label="referee")
    steady = [path(range(0, 160, 4), path_id=4, x=800), path(range(0, 160, 4), path_id=5, x=900)]
    jerseys = {
        1: {f: shirt((WHITE if f < 80 else BLACK, 20)) for f in range(0, 160, 4)},
        2: {f: shirt((BLACK if f < 80 else WHITE, 20)) for f in range(0, 160, 4)},
        3: {f: shirt((BLACK, 20)) for f in range(0, 160, 4)},
        4: {f: shirt((WHITE, 20)) for f in range(0, 160, 4)},
        5: {f: shirt((BLACK, 20)) for f in range(0, 160, 4)},
    }
    tracks = {"fps": 60.0, "step": 4, "frames": list(range(0, 160, 4)), "people": [first, second, referee, *steady], "ball": []}
    result = split_teams(tracks, jerseys, np.array(FLOOR, dtype=float), COURTS)
    players = [p for p in result["people"] if p["label"] == "player"]
    assert sorted(p["team"] for p in players) == [1, 1, 2, 2]
    assert all(len(p["points"]) == 40 for p in players)
    white = next(p for p in players if p["team"] == 1 and p["id"] != 4)
    assert [white["points"][0]["box"][0], white["points"][-1]["box"][0]] == [280, 300]
    assert [p["team"] for p in result["people"] if p["label"] == "referee"] == [None]
    assert result["cuts"]["colour"] == 2


def test_hidden_player_is_not_read(tmp_path):
    video = tmp_path / "clip.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 60, (320, 240))
    image = np.full((240, 320, 3), 200, dtype=np.uint8)
    for _ in range(4):
        writer.write(image)
    writer.release()
    behind = path([0], x=100, y=200, path_id=1)
    in_front = path([0], x=105, y=215, path_id=2)
    jerseys, _ = read_jerseys(video, [behind, in_front])
    assert list(jerseys[1]) == []
    assert list(jerseys[2]) == [0]
