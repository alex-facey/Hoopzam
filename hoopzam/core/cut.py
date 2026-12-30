# cuts clip into 5 second plays then it turns the plays to face the same basket
# matching needs plays of the same length and direction to compare them fairly
from bisect import bisect_right
from statistics import median

LENGTH, WIDTH = 94.0, 50.0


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

# picks the set of non overlapping windows with the highest total score
# taking the single best window first could block two other good ones
def pick_windows(scored, length):
    starts = [start for start, _ in scored]
    best = [(0.0, [])]
    for i, (start, score) in enumerate(scored):
        total, chosen = best[bisect_right(starts, start - length, 0, i)]
        best.append(max(best[i], (total + score, chosen + [start]), key=lambda option: option[0]))
    return best[-1][1]

# looks at where players are in the last second
# by the end of a play, players are usually at the basket being attacked
def attacks_right(paths, end, fps):
    spots = [spot for path in paths for spot in path["spots"]]
    last = [spot["x"] for spot in spots if spot["frame"] >= end - fps]
    return median(last or [spot["x"] for spot in spots]) > LENGTH / 2

# flips both x and y
# flipping both is a turn, so a play on the left wing stays on the left wig, flipping only x would make a mirror image
def rotate(paths):
    return [
        {**path, "spots": [{**spot, "x": round(LENGTH - spot["x"], 2), "y": round(WIDTH - spot["y"], 2)} for spot in path["spots"]]}
        for path in paths
    ]


def cut_clip(positions, seconds=5.0, min_completeness=0.5):
    fps, step = positions["fps"], positions["step"]
    length = round(seconds * fps)
    plays = []
    for shot, players in sorted(players_by_shot(positions).items()):
        frames = [spot["frame"] for path in players for spot in path["spots"]]
        scored = []
        for start in range(min(frames), max(frames) + step - length + 1, step):
            score = completeness(window_paths(players, start, length, step))
            if score >= min_completeness:
                scored.append((start, score))
        for start in pick_windows(scored, length):
            paths = window_paths(players, start, length, step)
            rotated = attacks_right(paths, start + length, fps)
            plays.append({
                "start": start,
                "end": start + length,
                "shot": shot,
                "rotated": rotated,
                "completeness": completeness(paths),
                "paths": rotate(paths) if rotated else paths,
            })
    return plays
