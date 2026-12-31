# scores how alike two plays are 
# search needs one number to rank plays by
import numpy as np
from scipy.optimize import linear_sum_assignment

from hoopzam.core.cut import WIDTH

SAMPLES = 25
PLAYERS = 10
MISSING_FEET = 18.0
NEAR_SECONDS = 0.5

# puts a play on 25 shared time steps, leaving gaps empty
# clips have different frame rates and broke paths, so they cant be compared frame by frame
def to_grid(piece):
    grid = np.full((PLAYERS, SAMPLES, 2), np.nan, dtype=np.float32)
    ids = [None] * PLAYERS
    start, end = piece["start_frame"], piece["end_frame"]
    times = start + (np.arange(SAMPLES) + 0.5) * (end - start) / SAMPLES
    paths = sorted(piece["paths"], key=lambda path: path["coverage"], reverse=True)
    for row, path in enumerate(paths[:PLAYERS]):
        spots = np.array(sorted(path["spots"]), dtype=float)
        frames = spots[:, 0]
        near = np.abs(times[:, None] - frames[None, :]).min(axis=1) <= NEAR_SECONDS * piece["fps"]
        grid[row, near, 0] = np.interp(times[near], frames, spots[:, 1])
        grid[row, near, 1] = np.interp(times[near], frames, spots[:, 2])
        ids[row] = path["id"]
    return grid, ids


def mirror(grid):
    flipped = grid.copy()
    flipped[..., 1] = WIDTH - flipped[..., 1]
    return flipped


def player_costs(grid, others, missing=MISSING_FEET):
    gaps = np.linalg.norm(grid[None, :, None] - others[:, None, :], axis=-1)
    
    # charegs 18 ft for a missing moment and caps big idstances
    # a play with only a few comarable players would otherwise look very closer
    return np.fmin(gaps, missing).mean(axis=-1)


def pair_players(costs):
    rows, columns = linear_sum_assignment(costs)
    return float(costs[rows, columns].mean()), columns


def compare(grid, others, missing=MISSING_FEET):
    scores = np.full(len(others), np.inf)
    flipped = np.zeros(len(others), dtype=bool)
    columns = np.zeros((len(others), PLAYERS), dtype=int)
    # mirror loop: tries the play normall and flipped\
    # the same action run on the other side of the floor is stil la match
    for turned, query in ((False, grid), (True, mirror(grid))):
        for i, costs in enumerate(player_costs(query, others, missing)):
            score, chosen = pair_players(costs)
            if score < scores[i]:
                scores[i], flipped[i], columns[i] = score, turned, chosen
    return scores, flipped, columns


def matched_pairs(grid, ids, other, other_ids, flipped, columns, missing=MISSING_FEET):
    costs = player_costs(mirror(grid) if flipped else grid, other[None], missing)[0]
    return [(ids[row], other_ids[column], float(costs[row, column])) for row, column in enumerate(columns) if costs[row, column] < missing]
