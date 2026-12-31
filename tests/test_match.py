import numpy as np

from hoopzam.core.cut import WIDTH
from hoopzam.core.match import MISSING_FEET, PLAYERS, SAMPLES, compare, matched_pairs, to_grid


def path(number, x, y, frames=range(50), speed=0.0):
    spots = [[frame, x + speed * frame, y, 0] for frame in frames]
    return {"id": number, "team": 1, "coverage": len(spots) / 50, "spots": spots}


def piece(paths):
    return {"start_frame": 0, "end_frame": 50, "fps": 10.0, "paths": paths}


def lineup(first=1, frames=range(50), speed=0.1):
    return [path(first + n, 5.0 + 3 * n, 4.0 + 4 * n, frames, speed) for n in range(PLAYERS)]


def score(one, other):
    grid = to_grid(piece(one))[0]
    scores, flipped, _ = compare(grid, to_grid(piece(other))[0][None])
    return scores[0], flipped[0]


def test_a_play_matches_itself():
    got, flipped = score(lineup(), lineup())
    assert got < 0.01
    assert not flipped


def test_pairs_players_whatever_order_they_are_in():
    mine, theirs = lineup(), lineup(first=101)[::-1]
    grid, ids = to_grid(piece(mine))
    other, other_ids = to_grid(piece(theirs))
    scores, flipped, columns = compare(grid, other[None])
    assert scores[0] < 0.01
    assert sorted((mine, theirs) for mine, theirs, _ in matched_pairs(grid, ids, other, other_ids, flipped[0], columns[0])) == [(n, n + 100) for n in range(1, 11)]


def test_a_mirrored_play_matches_and_says_it_was_flipped():
    mirrored = [path(n + 1, 5.0 + 3 * n, WIDTH - (4.0 + 4 * n), speed=0.1) for n in range(PLAYERS)]
    got, flipped = score(lineup(), mirrored)
    assert got < 0.01
    assert flipped


def test_a_gap_in_a_path_is_left_empty():
    grid = to_grid(piece([path(1, 10.0, 10.0, [*range(10), *range(40, 50)])]))[0]
    seen = ~np.isnan(grid[0, :, 0])
    assert seen[:5].all() and seen[-5:].all()
    assert not seen[8:17].any()


def test_missing_time_costs_the_missing_distance():
    got, _ = score(lineup(), lineup(frames=range(25)))
    assert MISSING_FEET * 0.3 < got < MISSING_FEET * 0.5


def test_few_comparable_players_cannot_rank_high():
    two_perfect = lineup()[:2]
    all_a_bit_off = [path(n + 1, 7.0 + 3 * n, 4.0 + 4 * n, speed=0.1) for n in range(PLAYERS)]
    assert score(lineup(), all_a_bit_off)[0] < score(lineup(), two_perfect)[0]


def test_an_empty_piece_scores_the_full_missing_distance():
    grid = to_grid(piece(lineup()))[0]
    empty = np.full((1, PLAYERS, SAMPLES, 2), np.nan)
    assert compare(grid, empty)[0][0] == MISSING_FEET
