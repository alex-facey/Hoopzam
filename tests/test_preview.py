import cv2
import numpy as np

from hoopzam.pipeline.preview import NO_TEAM, REFEREE, TEAM_COLOURS, draw_court, draw_frame, make_preview, path_colour, trail

POINTS = [{"frame": f, "box": [20 + f, 10, 40 + f, 60], "filled": False} for f in range(0, 20, 4)]
TRACKS = {
    "fps": 60.0,
    "step": 4,
    "frames": [0, 4, 8, 12, 16],
    "people": [{"id": 1, "label": "player", "shot": 0, "points": POINTS}],
    "ball": [{"frame": 0, "box": [100, 20, 110, 30], "filled": False}],
}


def test_trail_only_holds_recent_spots():
    assert trail(POINTS, 12, 8) == [(34, 60), (38, 60), (42, 60)]


def test_referees_are_grey_and_players_are_not():
    assert path_colour({"id": 1, "label": "referee"}) == REFEREE
    assert path_colour({"id": 1, "label": "player"}) != REFEREE


def test_players_get_their_team_colour():
    teams = [{"name": "BKN", "colour": "white"}, {"name": "DET", "colour": "black"}]
    assert path_colour({"id": 1, "label": "player", "team": 2}, teams) == TEAM_COLOURS["black"]
    assert path_colour({"id": 1, "label": "player", "team": None}, teams) == NO_TEAM
    assert path_colour({"id": 1, "label": "referee", "team": None}, teams) == REFEREE


def test_nothing_is_drawn_when_nobody_is_there():
    image = np.zeros((120, 160, 3), dtype=np.uint8)
    assert draw_frame(image.copy(), TRACKS, 0).any()
    assert not draw_frame(image.copy(), TRACKS, 400).any()


def test_preview_has_one_picture_per_tracked_frame(tmp_path):
    video = tmp_path / "clip.mp4"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 60, (160, 120))
    for _ in range(18):
        writer.write(np.zeros((120, 160, 3), dtype=np.uint8))
    writer.release()
    out_file = tmp_path / "out" / "clip.mp4"
    make_preview(video, TRACKS, out_file)
    capture = cv2.VideoCapture(str(out_file))
    assert int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) == 5
    assert capture.get(cv2.CAP_PROP_FPS) == 15
    capture.release()


def test_court_lines_land_where_the_matrix_says():
    image = np.zeros((500, 940, 3), dtype=np.uint8)
    draw_court(image, [[0.1, 0, 0], [0, 0.1, 0], [0, 0, 1]], [])
    assert image[250, 470].any()
    assert image[250, 190].any()
    assert not image[100, 350].any()


def test_unread_court_draws_no_lines():
    image = np.zeros((500, 940, 3), dtype=np.uint8)
    draw_court(image, None, [])
    assert not image[100:].any()
