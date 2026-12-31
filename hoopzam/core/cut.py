# cuts clip into 5 second plays then it turns the plays to face the same basket
# matching needs plays of the same length and direction to compare them fairly
from bisect import bisect_left
from statistics import median

LENGTH, WIDTH = 94.0, 50.0
SETTLED_FEET = 15.0
FEWEST_PLAYERS = 4


def players_by_shot(positions):
    shots = {}
    for path in positions["people"]:
        if path["label"] == "player":
            shots.setdefault(path["shot"], []).append(path)
    return shots


def window_paths(paths, start, length, step):
    samples = len(range(0, length, step))
    found = []
    for path in paths:
        spots = [spot for spot in path["spots"] if start <= spot["frame"] < start + length]
        seen = sum(not spot["filled"] for spot in spots)
        if seen:
            found.append({"id": path["id"], "team": path["team"], "coverage": seen / samples, "spots": spots})
    return sorted(found, key=lambda path: path["coverage"], reverse=True)

# squares each players coverage befroe adding them up
# two half paths then score less than one whole path, so broken stretches lose
def completeness(paths, players=10):
    return sum(path["coverage"] ** 2 for path in paths[:players]) / players

# decides which end each moment belongs to 
# while players run between ends , their postiion alone points the wrong way
def frame_sides(players):
    xs = {}
    for path in players:
        for spot in path["spots"]:
            xs.setdefault(spot["frame"], []).append(spot["x"])
    settled = {}
    for frame, values in xs.items():
        if len(values) >= FEWEST_PLAYERS and abs(median(values) - LENGTH / 2) > SETTLED_FEET:
            settled[frame] = median(values) > LENGTH / 2
    known = sorted(settled)
    if not known:
        right = median(x for values in xs.values() for x in values) > LENGTH / 2
        return dict.fromkeys(xs, right)
    return {frame: settled[known[min(bisect_left(known, frame), len(known) - 1)]] for frame in xs}


def attacks_right(sides, start, end):
    votes = [right for frame, right in sides.items() if start <= frame < end]
    return sum(votes) > len(votes) / 2


# flips both x and y
# flipping both is a turn, so a play on the left wing stays on the left wig, flipping only x would make a mirror image
def rotate(paths):
    return [
        {**path, "spots": [{**spot, "x": round(LENGTH - spot["x"], 2), "y": round(WIDTH - spot["y"], 2)} for spot in path["spots"]]}
        for path in paths
    ]


def piece_starts(first, last, stride):
    if last < first:
        return []
    starts = list(range(first, last + 1, stride))
    if starts[-1] != last:
        starts.append(last)
    return starts

# cuts a new 5 second piece every second
# two similar actions rarely start at the same moment in their clips
def cut_clip(positions, seconds=5.0, every=1.0, min_completeness=0.5, part=None):
    fps, step = positions["fps"], positions["step"]
    length = round(seconds * fps)
    stride = max(1, round(every * fps / step)) * step
    plays = []
    for shot, players in sorted(players_by_shot(positions).items()):
        frames = [spot["frame"] for path in players for spot in path["spots"]]
        sides = frame_sides(players)
        first, last = min(frames), max(frames) + step - length
        if part:
            first, last = max(first, part[0]), min(last, part[1] - length)
        for start in piece_starts(first, last, stride):
            paths = window_paths(players, start, length, step)
            score = completeness(paths)
            if score < min_completeness:
                continue
            rotated = attacks_right(sides, start, start + length)
            plays.append({
                "start": start,
                "end": start + length,
                "shot": shot,
                "rotated": rotated,
                "completeness": score,
                "paths": rotate(paths) if rotated else paths,
            })
    return plays
