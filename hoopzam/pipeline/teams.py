# splits players into their two respective teams, then uses the teams to repair the paths
# matching compares how each playr moved, so a path that mixes two players would give fals matches
import argparse
import json
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from hoopzam.core.clips import data_dir
from hoopzam.pipeline.court import convert, load_court
from hoopzam.pipeline.track import feet, fill_gaps, load_tracks, round_boxes, save_tracks

COLOUR_WORDS = {
    "white": (215, 215, 215), "black": (35, 35, 35), "gray": (130, 130, 130), "red": (45, 40, 175),
    "maroon": (50, 30, 105), "orange": (40, 110, 225), "yellow": (60, 190, 235), "green": (70, 105, 35),
    "teal": (140, 130, 30), "light blue": (215, 170, 110), "blue": (165, 80, 35), "navy": (80, 45, 25),
    "purple": (125, 50, 85), "pink": (170, 120, 230),
}


def uniform(box):
    x1, y1, x2, y2 = box
    width, height = x2 - x1, y2 - y1
    return [x1 + 0.3 * width, y1 + 0.18 * height, x2 - 0.3 * width, y1 + 0.6 * height]


def covered(area, box):
    width = min(area[2], box[2]) - max(area[0], box[0])
    height = min(area[3], box[3]) - max(area[1], box[1])
    if width <= 0 or height <= 0:
        return 0.0
    return width * height / ((area[2] - area[0]) * (area[3] - area[1]))


def jersey_pixels(image, box):
    x1, y1, x2, y2 = (max(0, round(v)) for v in uniform(box))
    patch = image[y1:y2, x1:x2]
    if patch.size < 90:
        return None
    small = cv2.resize(patch, (6, 14), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(float)


def floor_pixel(image, box):
    x, y = round((box[0] + box[2]) / 2), round(box[3])
    patch = image[y + 3:y + 13, max(0, x - 10):x + 10]
    if patch.size < 90:
        return None
    return np.median(cv2.cvtColor(patch, cv2.COLOR_BGR2LAB).reshape(-1, 3), axis=0)

# colletcs jersey pixels for each player skipping pictures where someone stands in front of the player is cut off
# if someone else is blocking another person youd be reading their jersey and not the player
def read_jerseys(video, people, max_covered=0.3):
    by_frame = {}
    for path in people:
        for point in path["points"]:
            by_frame.setdefault(point["frame"], []).append((path["id"], point))
    jerseys = {path["id"]: {} for path in people}
    floor = []
    capture = cv2.VideoCapture(str(video))
    index = 0
    while capture.grab():
        if index in by_frame:
            _, image = capture.retrieve()
            for path_id, point in by_frame[index]:
                in_front = [other["box"] for other_id, other in by_frame[index] if other_id != path_id and other["box"][3] > point["box"][3]]
                cut_off = point["box"][0] <= 2 or point["box"][2] >= image.shape[1] - 2
                if point["filled"] or cut_off or any(covered(uniform(point["box"]), box) > max_covered for box in in_front):
                    continue
                pixels = jersey_pixels(image, point["box"])
                if pixels is not None:
                    jerseys[path_id][index] = pixels
                spot = floor_pixel(image, point["box"])
                if spot is not None:
                    floor.append(spot)
        index += 1
    capture.release()
    return jerseys, np.median(floor, axis=0) if floor else None

# finds the two main jersey colours in the clip without being told them
# every game has different jerseys and an uplaoded clip has no labels
def two_colours(groups, rounds=20):
    groups = [np.array(group, dtype=float) for group in groups if len(group) >= 5]
    if len(groups) < 2:
        return None
    typical = np.array([np.median(group, axis=0) for group in groups])
    apart = np.linalg.norm(typical[:, None] - typical[None], axis=2)
    centres = typical[list(np.unravel_index(np.argmax(apart), apart.shape))]
    colours = np.concatenate(groups)
    for _ in range(rounds):
        nearest = np.argmin(np.linalg.norm(colours[:, None] - centres[None], axis=2), axis=1)
        if len(set(nearest)) < 2:
            return None
        centres = np.array([np.median(colours[nearest == side], axis=0) for side in (0, 1)])
    return centres

# one picture votes for a team or no vote if unclear
# floor and blue paint show up aroudn a player and can look like a jersey
# no vote is better than a wrong one
def vote(pixels, centres, floor=None, reach=40, min_used=0.25, min_share=0.65):
    apart = np.linalg.norm(pixels[:, None] - centres[None], axis=2)
    jersey = apart.min(axis=1) <= reach
    if floor is not None:
        jersey &= apart.min(axis=1) < 1.3 * np.linalg.norm(pixels - floor, axis=1)
    apart = apart[jersey]
    if len(apart) < min_used * len(pixels):
        return None
    second = float(np.mean(apart[:, 1] < apart[:, 0]))
    if second >= min_share:
        return 1
    return 0 if second <= 1 - min_share else None


def cast_votes(jerseys, centres, floor=None):
    votes = [(frame, vote(pixels, centres, floor)) for frame, pixels in sorted(jerseys.items())]
    return [(frame, side) for frame, side in votes if side is not None]

# finds where a path changes jersey for good , each change costs as much as 4 wrong votes
# one blurry picture shouldnt cut a good path but a lasting change means the tracker moved to another player
def same_colour_runs(votes, change_cost=4):
    if not votes:
        return []
    costs = [[float(votes[0][1] != side) for side in (0, 1)]]
    came_from = []
    for _, seen in votes[1:]:
        row, steps = [], []
        for side in (0, 1):
            stay, change = costs[-1][side], costs[-1][1 - side] + change_cost
            steps.append(side if stay <= change else 1 - side)
            row.append(min(stay, change) + (seen != side))
        costs.append(row)
        came_from.append(steps)
    side = int(np.argmin(costs[-1]))
    sides = [side]
    for steps in reversed(came_from):
        side = steps[side]
        sides.append(side)
    sides.reverse()
    runs = []
    for (frame, _), side in zip(votes, sides):
        if runs and runs[-1]["side"] == side:
            runs[-1]["last"] = frame
        else:
            runs.append({"side": side, "first": frame, "last": frame})
    return runs


def cut_at_colour_changes(path, votes):
    runs = same_colour_runs(votes)
    points = [point for point in path["points"] if not point["filled"]]
    pieces = []
    for i, run in enumerate(runs or [{"first": 0, "last": 0}]):
        first = run["first"] if i > 0 else -1
        last = run["last"] if i < len(runs) - 1 else float("inf")
        pieces.append({**path, "points": [p for p in points if first <= p["frame"] <= last]})
    return pieces


def pick_team(votes, points, min_votes=3, min_share=0.7):
    frames = {point["frame"] for point in points}
    counts = Counter(side for frame, side in votes if frame in frames)
    if sum(counts.values()) < min_votes:
        return None
    side, most = counts.most_common(1)[0]
    return side + 1 if most / sum(counts.values()) >= min_share else None


def floor_spots(points, courts):
    spots = []
    for point in points:
        matrix = courts.get(point["frame"])
        if matrix is not None:
            spots.append((point["frame"], convert(matrix, [feet(point["box"])])[0]))
    return spots

# guesses where the player shoudl be after the gap and scores how far off the new piece is, anything >1 is too far
# a player can only run so far in a short time, its in feet bc pixels change when the camera moves
def travel_score(first, second, courts, fps, base_feet=3.0, feet_per_second=9.0):
    before, after = floor_spots(first[-6:], courts), floor_spots(second[:3], courts)
    if not before or not after:
        return None
    last_frame, last_spot = before[-1]
    first_frame, first_spot = after[0]
    speed = (last_spot - before[0][1]) / max(1, last_frame - before[0][0])
    guess = last_spot + speed * (first_frame - last_frame) / 2
    gap = (second[0]["frame"] - first[-1]["frame"]) / fps
    return float(np.linalg.norm(first_spot - guess)) / (base_feet + feet_per_second * gap)


def cut_at_jumps(piece, courts, fps, step, min_steps=3):
    points = piece["points"]
    pieces, start = [], 0
    for i in range(1, len(points)):
        if points[i]["frame"] - points[i - 1]["frame"] < min_steps * step:
            continue
        score = travel_score(points[start:i], points[i:], courts, fps)
        if score is not None and score > 1:
            pieces.append({**piece, "points": points[start:i]})
            start = i
    return pieces + [{**piece, "points": points[start:]}]


def join_score(first, second, courts, fps, max_seconds=2.0, max_overlap=0.35):
    if first["shot"] != second["shot"] or first["team"] is None or first["team"] != second["team"]:
        return None
    start, end = second["points"][0]["frame"], first["points"][-1]["frame"]
    if not -max_overlap <= (start - end) / fps <= max_seconds or end >= second["points"][-1]["frame"]:
        return None
    earlier = [point for point in first["points"] if point["frame"] < start]
    return travel_score(earlier, second["points"], courts, fps) if earlier else None

# joins two pieces only if no other teamate fits nearly as well
# a broken path has a gap you can see but a wrong join marks a movement no player really made
def choose_joins(pieces, courts, fps, clear_by=0.5):
    scores = {}
    for i, first in enumerate(pieces):
        for j, second in enumerate(pieces):
            score = join_score(first, second, courts, fps) if i != j else None
            if score is not None:
                scores[i, j] = score
    joins = {}
    for (i, j), score in scores.items():
        rivals = [other for (a, b), other in scores.items() if (a == i) != (b == j)]
        if score <= 1 and all(other >= score + clear_by for other in rivals):
            joins[i] = j
    return joins


def join_pieces(pieces, joins):
    joined = []
    for i, piece in enumerate(pieces):
        if i in joins.values():
            continue
        points, places = list(piece["points"]), []
        while i in joins:
            i = joins[i]
            start = pieces[i]["points"][0]["frame"]
            points = [point for point in points if point["frame"] < start]
            places.append([points[-1]["frame"], start])
            points += pieces[i]["points"]
        joined.append({**piece, "points": points, "joins": places})
    return joined

# matches the two colours to the games team names, always in the same order
# the colours came out in random order, so without this teams could switch in different clips
def name_teams(centres, colours=None):
    words = {word: cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2LAB)[0, 0].astype(float) for word, bgr in COLOUR_WORDS.items()}
    if colours and all(word in words for word in colours.values()):
        names = list(colours)
        miss = [[np.linalg.norm(centre - words[colours[name]]) for name in names] for centre in centres]
        order = names if miss[0][0] + miss[1][1] <= miss[0][1] + miss[1][0] else names[::-1]
        teams = [{"name": name, "colour": colours[name]} for name in order]
        return (centres, teams) if order == names else (centres[::-1], teams[::-1])
    centres = centres[np.argsort(-centres[:, 0])]
    nearest = [min(words, key=lambda word: np.linalg.norm(centre - words[word])) for centre in centres]
    return centres, [{"name": None, "colour": word} for word in nearest]


def game_colours(labels_dir, game):
    file = Path(labels_dir) / f"{game}_color.json"
    parts = game.split("-")
    if not file.exists() or len(parts) < 3:
        return None
    colours = json.loads(file.read_text())
    return {parts[0].upper(): colours["1"], parts[2].upper(): colours["2"]}


def split_teams(tracks, jerseys, floor, courts, colours=None, min_points=5):
    players = [path for path in tracks["people"] if path["label"] == "player"]
    centres = two_colours([[np.median(pixels, axis=0) for pixels in jerseys[path["id"]].values()] for path in players])
    if centres is None:
        people = [{**path, "team": None} for path in tracks["people"]]
        return {**tracks, "people": people, "teams": [], "cuts": {"colour": 0, "jump": 0, "ids": []}}
    centres, teams = name_teams(centres, colours)
    pieces, votes, cuts = [], {}, {"colour": 0, "jump": 0, "ids": []}
    for path in players:
        votes[path["id"]] = cast_votes(jerseys[path["id"]], centres, floor)
        runs = cut_at_colour_changes(path, votes[path["id"]])
        jumps = 0
        for run in runs:
            parts = cut_at_jumps(run, courts, tracks["fps"], tracks["step"])
            jumps += len(parts) - 1
            for piece in parts:
                if len(piece["points"]) >= min_points:
                    pieces.append({**piece, "team": pick_team(votes[path["id"]], piece["points"])})
        cuts["colour"] += len(runs) > 1
        cuts["jump"] += jumps
        if len(runs) > 1 or jumps:
            cuts["ids"].append(path["id"])
    joined = join_pieces(pieces, choose_joins(pieces, courts, tracks["fps"]))
    joined += [{**path, "team": None} for path in tracks["people"] if path["label"] != "player"]
    used, people = set(), []
    next_id = max((path["id"] for path in tracks["people"]), default=0) + 1
    for path in joined:
        if path["id"] in used:
            path = {**path, "id": next_id}
            next_id += 1
        used.add(path["id"])
        real = [point for point in path["points"] if not point["filled"]]
        points = round_boxes(fill_gaps(real, tracks["step"], 2.0 * tracks["fps"]))
        people.append({**path, "points": points})
    return {**tracks, "people": people, "teams": teams, "cuts": cuts}


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("clip")
    parser.add_argument("--tracks", default=root / "tracks")
    parser.add_argument("--court", default=root / "court")
    parser.add_argument("--labels", default=root / "labels")
    parser.add_argument("--out", default=root / "teams")
    args = parser.parse_args()

    clip = Path(args.clip)
    name = Path(clip.parent.name) / f"{clip.stem}.json"
    tracks = load_tracks(Path(args.tracks) / name)
    _, courts = load_court(Path(args.court) / name)
    jerseys, floor = read_jerseys(clip, tracks["people"])
    result = split_teams(tracks, jerseys, floor, courts, game_colours(args.labels, clip.parent.name))
    save_tracks(result, Path(args.out) / name)
    counts = Counter(path["team"] for path in result["people"] if path["label"] == "player")
    for number, team in enumerate(result["teams"], start=1):
        print(f"{clip.name}: team {number} is {team['name'] or 'unnamed'} in {team['colour']}, {counts[number]} paths")
    print(f"{clip.name}: {counts[None]} player paths without a team, saved {Path(args.out) / name}")


if __name__ == "__main__":
    main()
