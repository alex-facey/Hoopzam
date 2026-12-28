from hoopzam.pipeline.positions import on_court, place_people

TENTH = [[0.1, 0, 0], [0, 0.1, 0], [0, 0, 1]]


def tracks(*boxes):
    points = [{"frame": f * 4, "box": box, "filled": False} for f, box in enumerate(boxes)]
    return {"people": [{"id": 1, "label": "player", "shot": 0, "points": points}]}


def test_uses_the_feet_not_the_middle_of_the_box():
    placed = place_people(tracks([100, 100, 140, 200]), {0: TENTH})
    assert placed[0]["spots"] == [{"frame": 0, "x": 12.0, "y": 20.0, "filled": False}]


def test_skips_frames_where_the_court_cannot_be_read():
    box = [100, 100, 140, 200]
    placed = place_people(tracks(box, box, box), {0: TENTH, 4: None})
    assert [s["frame"] for s in placed[0]["spots"]] == [0]


def test_people_far_off_the_court_are_left_out():
    assert place_people(tracks([100, 600, 140, 900]), {0: TENTH}) == []


def test_on_court_allows_a_step_out_of_bounds():
    assert on_court(-3, 25)
    assert not on_court(-20, 25)


def test_a_still_player_stays_put_while_the_camera_moves():
    moved = [[0.1, 0, -5], [0, 0.1, 0], [0, 0, 1]]
    placed = place_people(tracks([100, 100, 140, 200], [150, 100, 190, 200]), {0: TENTH, 4: moved})
    assert [(s["x"], s["y"]) for s in placed[0]["spots"]] == [(12.0, 20.0), (12.0, 20.0)]
