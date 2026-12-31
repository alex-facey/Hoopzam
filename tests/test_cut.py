from hoopzam.core.cut import LENGTH, WIDTH, completeness, cut_clip, piece_starts, window_paths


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


def test_pieces_start_every_stride_and_reach_the_end():
    assert piece_starts(0, 25, 10) == [0, 10, 20, 25]
    assert piece_starts(0, 20, 10) == [0, 10, 20]
    assert piece_starts(0, -1, 10) == []


def test_cuts_overlapping_five_second_pieces():
    plays = cut_clip(clip([path(n, range(75)) for n in range(10)]))
    assert [play["start"] for play in plays] == [0, 10, 20, 25]
    assert all(play["end"] - play["start"] == 50 for play in plays)


def test_leaves_out_pieces_with_broken_paths():
    broken = [path(n, range(0, 10)) for n in range(10)]
    whole = [path(n + 10, range(40, 100)) for n in range(10)]
    assert min(play["start"] for play in cut_clip(clip(broken + whole))) >= 10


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


def moving(number, spots):
    return {"id": number, "label": "player", "team": 1, "shot": 0, "spots": [{"frame": frame, "x": x, "y": 10.0, "filled": False} for frame, x in enumerate(spots)]}


def test_pieces_of_one_possession_face_the_same_basket():
    xs = [14.0] * 60 + [47.0] * 10
    plays = cut_clip(clip([moving(n, xs) for n in range(10)]))
    assert len(plays) > 1
    assert not any(play["rotated"] for play in plays)


def test_running_to_the_other_end_counts_as_the_new_direction():
    xs = [14.0] * 10 + [50.0] * 30 + [80.0] * 10
    assert cut_clip(clip([moving(n, xs) for n in range(10)]))[0]["rotated"]


def test_a_frame_with_very_few_players_does_not_set_the_direction():
    people = [moving(n, [14.0] * 50) for n in range(10)]
    people.append(path(20, range(50, 90), x=90.0))
    assert not cut_clip(clip(people))[0]["rotated"]


def test_only_a_chosen_part_is_cut():
    whole = clip([path(n, range(120)) for n in range(10)])
    assert [play["start"] for play in cut_clip(whole, part=(23, 80))] == [23, 30]
    assert [play["start"] for play in cut_clip(whole, part=(23, 73))] == [23]
    assert [play["start"] for play in cut_clip(whole, part=(100, 150))] == []
