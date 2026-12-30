from hoopzam.core.cut import LENGTH, WIDTH, completeness, cut_clip, pick_windows, window_paths


def path(number, frames, x=20.0, y=10.0, shot=0, label="player", filled=False):
    spots = [{"frame": frame, "x": x, "y": y, "filled": filled} for frame in frames]
    return {"id": number, "label": label, "team": 1, "shot": shot, "spots": spots}


def clip(people):
    return {"fps": 10.0, "step": 1, "teams": [], "people": people}


def test_whole_path_counts_more_than_two_halves():
    whole = window_paths([path(1, range(50))], 0, 50, 1)
    halves = window_paths([path(1, range(25)), path(2, range(25, 50))], 0, 50, 1)
    assert completeness(whole) > completeness(halves)


def test_filled_spots_are_not_counted_as_seen():
    people = [path(1, range(25)), path(1, range(25, 50), filled=True)]
    assert [found["coverage"] for found in window_paths(people, 0, 50, 1)] == [0.5]


def test_picked_windows_never_overlap():
    scored = [(0, 0.6), (1, 0.9), (50, 0.6), (51, 0.7)]
    assert pick_windows(scored, 50) == [1, 51]


def test_two_plays_beat_one_slightly_better_play():
    scored = [(0, 0.6), (25, 0.9), (50, 0.6)]
    assert pick_windows(scored, 50) == [0, 50]


def test_cuts_five_second_plays():
    plays = cut_clip(clip([path(n, range(120)) for n in range(10)]))
    assert len(plays) == 2
    assert all(play["end"] - play["start"] == 50 for play in plays)
    assert plays[0]["end"] <= plays[1]["start"]


def test_picks_the_stretch_with_whole_paths():
    broken = [path(n, range(0, 20)) for n in range(10)]
    whole = [path(n + 10, range(20, 70)) for n in range(10)]
    plays = cut_clip(clip(broken + whole))
    assert [play["start"] for play in plays] == [20]
    assert plays[0]["completeness"] == 1.0


def test_short_or_empty_stretches_make_no_play():
    assert cut_clip(clip([path(n, range(40)) for n in range(10)])) == []
    assert cut_clip(clip([path(1, range(60))])) == []
    assert cut_clip(clip([])) == []


def test_a_play_never_crosses_a_camera_cut():
    people = [path(n, range(40), shot=0) for n in range(10)] + [path(n + 10, range(40, 80), shot=1) for n in range(10)]
    assert cut_clip(clip(people)) == []


def test_referees_are_left_out():
    people = [path(n, range(50)) for n in range(10)] + [path(99, range(50), label="referee")]
    assert 99 not in [found["id"] for found in cut_clip(clip(people))[0]["paths"]]


def test_right_end_is_turned_to_the_left_end():
    play = cut_clip(clip([path(n, range(50), x=80.0, y=10.0) for n in range(10)]))[0]
    assert play["rotated"]
    spot = play["paths"][0]["spots"][0]
    assert (spot["x"], spot["y"]) == (LENGTH - 80.0, WIDTH - 10.0)


def test_left_end_is_left_alone():
    play = cut_clip(clip([path(n, range(50), x=14.0) for n in range(10)]))[0]
    assert not play["rotated"]
    assert play["paths"][0]["spots"][0]["x"] == 14.0


def test_direction_comes_from_where_the_play_ends():
    people = [path(n, range(35), x=20.0) for n in range(10)]
    for number, person in enumerate(people):
        person["spots"] += path(number, range(35, 50), x=80.0)["spots"]
    assert cut_clip(clip(people))[0]["rotated"]
