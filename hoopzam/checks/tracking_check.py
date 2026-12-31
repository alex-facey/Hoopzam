# compares the apps tracking with the answers I gave by hand clicking points on the court
# matching only works if the positions are accurate
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from hoopzam.core.clips import data_dir
from hoopzam.core.search import check_clips, split_clips
from hoopzam.pipeline.court import COURT_POINTS, FAST_EVERY, FAST_REACH, LENGTH, NOT_PAINTED, WIDTH, convert, frames_to_read, load_court, map_clip, save_court
from hoopzam.pipeline.detect import load_boxes
from hoopzam.pipeline.positions import place_people
from hoopzam.pipeline.preview import court_lines
from hoopzam.pipeline.teams import choose_joins
from hoopzam.pipeline.track import load_tracks

# list of court spots with there real position in feet
# NBA courts are all the same size so the right answer for each spot is already known
SPOTS = {
    "far elbow": (19, 17, "The free throw line: its end on the FAR side"),
    "near elbow": (19, 33, "The free throw line: its end CLOSEST TO THE CAMERA"),
    "far paint": (0, 17, "Where the paint touches the line under the basket, on the FAR side"),
    "near paint": (0, 33, "Where the paint touches the line under the basket, CLOSEST TO THE CAMERA"),
    "far three": (0, 3, "Where the three-point line touches the line under the basket, on the FAR side"),
    "near three": (0, 47, "Where the three-point line touches the line under the basket, CLOSEST TO THE CAMERA"),
    "far corner": (0, 0, "The corner of the whole court, on the FAR side"),
    "far mark": (28, 0, "The short line that sticks into the court from the FAR sideline: click where it touches the sideline"),
    "near mark": (28, 50, "The short line that sticks into the court from the sideline CLOSEST TO THE CAMERA: click where it touches the sideline"),
    "far half": (47, 0, "Where the half-court line touches the FAR sideline"),
    "near half": (47, 50, "Where the half-court line touches the sideline CLOSEST TO THE CAMERA"),
}
COUNT = "How many players can you see on the court? Count partly hidden ones. Leave out referees, coaches and the bench."
# sets the pass marks for each court error, players found, readable clips
MAX_ERROR = 2.0
MIN_FOUND = 0.85
MIN_READABLE = 14


def spot_feet(spot):
    end, name = spot.split(" ", 1)
    x, y, _ = SPOTS[name]
    return (LENGTH - x if end == "R" else x), y


def list_questions(pictures):
    return [(i, spot) for i, picture in enumerate(pictures) for spot in [*picture["spots"], "count"]]


def load_answers(file):
    return json.loads(Path(file).read_text()) if Path(file).exists() else []

# writes your answers to a spare file, then swaps it in
# if the tool crashes while saving, the old answers are still saf
def save_answers(answers, file):
    spare = Path(file).with_suffix(".tmp")
    spare.write_text(json.dumps(answers))
    spare.replace(file)


def grab_frame(video, frame):
    capture = cv2.VideoCapture(str(video))
    capture.set(cv2.CAP_PROP_POS_FRAMES, frame)
    ok, image = capture.read()
    capture.release()
    if not ok:
        raise ValueError(f"can't read frame {frame} of {video}")
    return image


def zoom(image, x, y, reach=22, size=352):
    padded = cv2.copyMakeBorder(image, reach, reach, reach, reach, cv2.BORDER_CONSTANT)
    x, y = int(round(x)), int(round(y))
    crop = cv2.resize(padded[y:y + 2 * reach + 1, x:x + 2 * reach + 1], (size, size), interpolation=cv2.INTER_NEAREST)
    cv2.line(crop, (size // 2, 0), (size // 2, size), (0, 0, 255), 1)
    cv2.line(crop, (0, size // 2), (size, size // 2), (0, 0, 255), 1)
    return crop

# the winfow where I click spots and count players
class ClickTool:
    def __init__(self, pictures, clips, out_file):
        import ctypes
        import tkinter as tk

        if hasattr(ctypes, "windll"):
            ctypes.windll.user32.SetProcessDPIAware()
        self.tk = tk
        self.pictures, self.clips, self.out_file = pictures, Path(clips), Path(out_file)
        self.questions = list_questions(pictures)
        self.answers = load_answers(out_file)
        self.shown = None
        self.root = tk.Tk()
        self.root.title("Hoopzam tracking check")
        self.scale = min((self.root.winfo_screenwidth() - 440) / 1280, (self.root.winfo_screenheight() - 140) / 720)
        self.view = tk.Canvas(self.root, width=int(1280 * self.scale), height=int(720 * self.scale), cursor="crosshair", highlightthickness=0)
        self.view.pack(side="left")
        side = tk.Frame(self.root, padx=16, pady=10)
        side.pack(side="left", fill="y")
        self.progress = tk.Label(side, font=("Segoe UI", 11), fg="#666")
        self.progress.pack(anchor="w")
        self.ask = tk.Label(side, font=("Segoe UI", 14, "bold"), wraplength=370, justify="left", height=6, anchor="nw")
        self.ask.pack(anchor="w", pady=6)
        self.court = tk.Canvas(side, width=376, height=230, bg="white", highlightthickness=0)
        self.court.pack()
        self.numbers = tk.Frame(side)
        self.numbers.pack(pady=8)
        self.number_buttons = [tk.Button(self.numbers, text=str(n), width=4, font=("Segoe UI", 12), command=lambda n=n: self.answer(n)) for n in range(12)]
        for n, button in enumerate(self.number_buttons):
            button.grid(row=n // 6, column=n % 6, padx=2, pady=2)
        row = tk.Frame(side)
        row.pack(pady=4)
        tk.Button(row, text="Undo", width=12, font=("Segoe UI", 12), command=self.undo).pack(side="left", padx=4)
        tk.Button(row, text="Skip", width=12, font=("Segoe UI", 12), command=lambda: self.answer(None)).pack(side="left", padx=4)
        self.lens = tk.Label(side)
        self.lens.pack(pady=6)
        self.view.bind("<Motion>", self.move)
        self.view.bind("<Button-1>", self.click)
        self.show()

    def photo(self, image):
        return self.tk.PhotoImage(data=cv2.imencode(".png", image)[1].tobytes())

    def question(self):
        return self.questions[len(self.answers)] if len(self.answers) < len(self.questions) else None

    def show(self):
        if self.question() is None:
            self.view.delete("all")
            self.shown = None
            self.progress.config(text="")
            self.ask.config(text="All done, thank you! Everything is saved. You can close this window.")
            self.court.delete("all")
            return
        index, spot = self.question()
        picture = self.pictures[index]
        if self.shown != index:
            self.image = grab_frame(self.clips / picture["game"] / f"{picture['clip']}.mp4", picture["frame"])
            size = (int(self.image.shape[1] * self.scale), int(self.image.shape[0] * self.scale))
            self.background = self.photo(cv2.resize(self.image, size, interpolation=cv2.INTER_LINEAR))
            self.shown = index
        self.view.delete("all")
        self.view.create_image(0, 0, image=self.background, anchor="nw")
        for (i, _), answer in zip(self.questions, self.answers):
            if i == index and isinstance(answer, list):
                x, y = answer[0] * self.scale, answer[1] * self.scale
                self.view.create_oval(x - 6, y - 6, x + 6, y + 6, outline="yellow", width=2)
        practice = "PRACTICE, doesn't count.  " if picture["group"] == "practice" else ""
        self.progress.config(text=f"{practice}Picture {index + 1} of {len(self.pictures)}")
        self.ask.config(text=COUNT if spot == "count" else SPOTS[spot.split(" ", 1)[1]][2])
        for button in self.number_buttons:
            button.config(state="normal" if spot == "count" else "disabled")
        self.draw_court(None if spot == "count" else spot)

    def draw_court(self, spot):
        self.court.delete("all")
        size, left, top = 3.8, 9, 18
        for line in court_lines():
            self.court.create_line([(left + x * size, top + y * size) for x, y in line], fill="#444")
        self.court.create_text(188, 8, text="far side", fill="#666")
        self.court.create_text(188, 220, text="camera side", fill="#666")
        if spot:
            x, y = spot_feet(spot)
            x, y = left + x * size, top + y * size
            self.court.create_oval(x - 6, y - 6, x + 6, y + 6, fill="red", outline="")

    def pixel(self, event):
        height, width = self.image.shape[:2]
        return min(max(event.x / self.scale, 0), width - 1), min(max(event.y / self.scale, 0), height - 1)

    def move(self, event):
        if self.shown is not None:
            self.close_up = self.photo(zoom(self.image, *self.pixel(event)))
            self.lens.config(image=self.close_up)

    def click(self, event):
        if self.question() and self.question()[1] != "count":
            self.answer([round(v, 1) for v in self.pixel(event)])

    def answer(self, value):
        if self.question() is None:
            return
        self.answers.append(value)
        save_answers(self.answers, self.out_file)
        self.show()

    def undo(self):
        if self.answers:
            self.answers.pop()
            save_answers(self.answers, self.out_file)
            self.show()

# turns your click into feet and measures how far it is from the real spot
# pixels mean different distances in different parts of the picture  and we alr know fete are the same everywhere
def court_errors(picture, clicks, matrix):
    rows = []
    for spot, click in zip(picture["spots"], clicks):
        if click is None:
            continue
        error = None
        if matrix is not None:
            error = float(np.linalg.norm(convert(matrix, [click])[0] - spot_feet(spot)))
        rows.append({"spot": spot, "error": error, "half": picture["half"], "fast": picture["fast"], "game": picture["game"], "clip": picture["clip"], "frame": picture["frame"]})
    return rows


def players_at(people, frame):
    return sum(p["label"] == "player" and any(s["frame"] == frame for s in p["spots"]) for p in people)

# finds the 5 seconds of a clip where the court was read the best
def best_stretch(courts, fps, step, seconds=5):
    size = max(1, round(seconds * fps / step))
    read = np.array([courts[f] is not None for f in sorted(courts)], dtype=float)
    if len(read) < size:
        return 0.0
    return float(np.convolve(read, np.ones(size), "valid").max() / size)


def is_readable(courts, fps, step, min_share=0.9):
    return best_stretch(courts, fps, step) >= min_share


def readable_label(courts, fps, step, seconds=5):
    if len(courts) < round(seconds * fps / step):
        return "too short to judge"
    return "readable" if is_readable(courts, fps, step) else "NOT readable"

# counts player paths that start or stop mid play while the player is away from the pictures edge
# a player leaving the picture is normal, A path that stops in the middle means the app lost them
def broken_ids(tracks, people, width=1280, height=720, edge=15, slack=3):
    on_court = {p["id"] for p in people}
    shots = {}
    for path in tracks["people"]:
        frames = [p["frame"] for p in path["points"]]
        first, last = shots.get(path["shot"], (frames[0], frames[-1]))
        shots[path["shot"]] = min(first, frames[0]), max(last, frames[-1])
    total, broken = 0, []
    for path in tracks["people"]:
        if path["label"] != "player" or path["id"] not in on_court:
            continue
        total += 1
        first, last = shots[path["shot"]]
        ends = [(path["points"][0], path["points"][0]["frame"] - first), (path["points"][-1], last - path["points"][-1]["frame"])]
        for point, missing in ends:
            x1, y1, x2, y2 = point["box"]
            inside = x1 > edge and x2 < width - edge and y2 < height - edge
            if missing > slack * tracks["step"] and inside:
                broken.append(path["id"])
                break
    return broken, total


def broken_paths(tracks, people):
    broken, total = broken_ids(tracks, people)
    return len(broken), total


def summary(rows):
    errors = [r["error"] for r in rows if r["error"] is not None]
    if not errors:
        return "no clicks on readable frames"
    unread = len(rows) - len(errors)
    return f"typical {np.median(errors):.2f} ft, worst 10% above {np.percentile(errors, 90):.2f} ft ({len(errors)} clicks, {unread} more on frames the app couldn't read)"

# works out the share of visible players the app found without credit for extra ones found
def found_share(counts):
    seen = sum(c["seen"] for c in counts)
    return sum(min(c["seen"], c["app"]) for c in counts) / seen if seen else 0.0


def verdict(error, found, readable):
    if error <= MAX_ERROR and found >= MIN_FOUND and readable >= MIN_READABLE:
        return "GO"
    return "NO GO"


def score(pictures, answers, root, folder="tracks", court="court"):
    given = dict(zip(list_questions(pictures), answers))
    rows, counts, clips = [], [], {}
    for i, picture in enumerate(pictures):
        name = Path(picture["game"]) / f"{picture['clip']}.json"
        if name not in clips:
            _, courts = load_court(root / court / name)
            tracks = load_tracks(root / folder / name)
            people = place_people(tracks, courts)
            clips[name] = {"courts": courts, "tracks": tracks, "people": people, "game": picture["game"], "clip": picture["clip"], "fast": picture["fast"]}
        clip = clips[name]
        matrix = clip["courts"].get(picture["frame"])
        rows += court_errors(picture, [given[i, spot] for spot in picture["spots"]], matrix)
        if given[i, "count"] is not None:
            counts.append({"seen": given[i, "count"], "app": players_at(clip["people"], picture["frame"]), "read": matrix is not None, "game": picture["game"]})
    return rows, counts, list(clips.values())


def report(pictures, answers, root, folder="tracks", court="court"):
    rows, counts, clips = score(pictures, answers, root, folder, court)
    print("Court error")
    print(f"  all: {summary(rows)}")
    for game in dict.fromkeys(p["game"] for p in pictures):
        print(f"  {game}: {summary([r for r in rows if r['game'] == game])}")
    print(f"  half-court pictures: {summary([r for r in rows if r['half']])}")
    print(f"  all other pictures: {summary([r for r in rows if not r['half']])}")
    print(f"  fast-break clips: {summary([r for r in rows if r['fast']])}")
    print(f"  far side: {summary([r for r in rows if ' far ' in r['spot']])}")
    print(f"  camera side: {summary([r for r in rows if ' near ' in r['spot']])}")
    print("Players")
    extra = sum(max(0, c["app"] - c["seen"]) for c in counts)
    print(f"  found {found_share(counts):.1%} of {sum(c['seen'] for c in counts)} in {len(counts)} pictures, plus {extra} extra")
    print(f"  only pictures where the court was read: {found_share([c for c in counts if c['read']]):.1%}")
    print("Clips")
    readable = all_broken = all_paths = 0
    for clip in clips:
        fps, step = clip["tracks"]["fps"], clip["tracks"]["step"]
        broken, total = broken_paths(clip["tracks"], clip["people"])
        label = readable_label(clip["courts"], fps, step)
        readable += label == "readable"
        all_broken += broken
        all_paths += total
        clip_rows = [r for r in rows if (r["game"], r["clip"]) == (clip["game"], clip["clip"])]
        read = sum(m is not None for m in clip["courts"].values())
        print(f"  {clip['game'][:10]} {clip['clip']}{' (fast break)' if clip['fast'] else ''}: {label}, court in {read} of {len(clip['courts'])} frames, {broken} of {total} paths broken, {summary(clip_rows)}")
    errors = [r["error"] for r in rows if r["error"] is not None]
    typical = float(np.median(errors)) if errors else float("inf")
    print(f"Readable clips: {readable} of {len(clips)}")
    print(f"Broken paths: {all_broken} of {all_paths}")
    return typical, found_share(counts), readable


def team_crowds(tracks):
    counts = {}
    for path in tracks["people"]:
        if path["label"] == "player" and path["team"]:
            for point in path["points"]:
                key = point["frame"], path["team"]
                counts[key] = counts.get(key, 0) + 1
    return sum(count > 5 for count in counts.values()), 2 * len(tracks["frames"])

# hides all players at one moment, joins them again and counts right, wrong, and left broken
def hide_everyone(tracks, courts, start, seconds, min_points=5):
    end = start + seconds * tracks["fps"]
    slack = 2 * tracks["step"]
    pieces, answers = [], {}
    for path in tracks["people"]:
        if path["label"] != "player" or not path["team"]:
            continue
        points = [point for point in path["points"] if not point["filled"]]
        before = [point for point in points if point["frame"] <= start]
        after = [point for point in points if point["frame"] >= end]
        for part in (before, after):
            if len(part) >= min_points:
                pieces.append({**path, "points": part})
        if min(len(before), len(after)) >= min_points and start - before[-1]["frame"] <= slack and after[0]["frame"] - end <= slack:
            answers[len(pieces) - 2] = len(pieces) - 1
    joins = choose_joins(pieces, courts, tracks["fps"])
    right = sum(joins.get(i) == j for i, j in answers.items())
    wrong = sum(i in joins and joins[i] != j for i, j in answers.items())
    return right, wrong, len(answers) - right - wrong


def hide_test(clips, seconds, every=0.5):
    total = np.zeros(3, dtype=int)
    for clip in clips:
        tracks = clip["after"]
        fps, frames = tracks["fps"], tracks["frames"]
        for start in range(frames[0] + round(every * fps), frames[-1] - round(every * fps), round(every * fps)):
            total += hide_everyone(tracks, clip["courts"], start, seconds)
    return total


def join_picture(video, path, join, shots=4):
    last, first = join
    real = [point for point in path["points"] if not point["filled"]]
    before = [point for point in real if point["frame"] <= last]
    after = [point for point in real if point["frame"] >= first]
    crops = []
    for points in (before[-15:], after[:15]):
        for i in np.linspace(0, len(points) - 1, shots).astype(int):
            image = grab_frame(video, points[i]["frame"])
            x1, y1, x2, y2 = (max(0, round(v)) for v in points[i]["box"])
            crops.append(cv2.resize(image[y1:y2, x1:x2], (110, 230)))
        crops.append(np.full((230, 10, 3), 255, dtype=np.uint8))
    return np.hstack(crops[:-1])


def join_report(names, root, out_dir):
    clips = []
    totals = np.zeros(9, dtype=int)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in names:
        _, courts = load_court(root / "court" / name)
        before, after = load_tracks(root / "tracks" / name), load_tracks(root / "teams" / name)
        clips.append({"after": after, "courts": courts})
        old_ids, old_total = broken_ids(before, place_people(before, courts))
        old = len(old_ids)
        placed = {path["id"] for path in place_people(before, courts)}
        bad = set(old_ids) | set(after["cuts"]["ids"]) & placed
        new, new_total = broken_paths(after, place_people(after, courts))
        joined = [(path, join) for path in after["people"] for join in path.get("joins", [])]
        crowded, checked = team_crowds(after)
        totals += [old, old_total, after["cuts"]["colour"], after["cuts"]["jump"], len(joined), new, new_total, crowded, old_total - len(bad)]
        print(f"  {name.parent.name[:10]} {name.stem}: broken {old} of {old_total} before, {new} of {new_total} after. {after['cuts']['colour']} paths changed jersey, {after['cuts']['jump']} impossible jumps, {len(joined)} joins, more than 5 in a team {crowded} of {checked} times")
        for path, join in joined:
            picture = join_picture(root / "clips" / name.with_suffix(".mp4"), path, join)
            cv2.imwrite(str(out_dir / f"{name.parent.name[:3]}_{name.stem}_id{path['id']}_{join[0]}-{join[1]}.png"), picture)
    print(f"Broken paths: {totals[0]} of {totals[1]} before, {totals[5]} of {totals[6]} after")
    print(f"Whole and never cut: {totals[8]} of {totals[1]} before. Whole: {totals[6] - totals[5]} of {totals[6]} after")
    print(f"Mistakes undone: {totals[2]} paths that changed jersey, {totals[3]} impossible jumps")
    print(f"Joins made: {totals[4]}, pictures in {out_dir}")
    print("Hide every player at once, then join them again")
    for seconds in (0.25, 0.5, 1.0, 1.5, 2.0):
        right, wrong, left = hide_test(clips, seconds)
        print(f"  {seconds} seconds: {right} right, {wrong} wrong, {left} left broken")


def fast_courts(points, boxes, every, reach):
    frames = frames_to_read([entry["frame"] for entry in boxes["frames"]], every)
    return map_clip({frame: points.get(frame, []) for frame in frames}, boxes, reach)


def point_errors(points, courts, frames):
    errors = []
    for frame in frames:
        good = [p for p in points.get(frame, []) if p["score"] >= 0.5 and p["id"] not in NOT_PAINTED]
        if courts.get(frame) is not None and len(good) >= 5:
            landed = convert(courts[frame], [p["spot"] for p in good])
            errors.append(float(np.median(np.linalg.norm(landed - COURT_POINTS[[p["id"] for p in good]], axis=1))))
    return errors


def player_spots(tracks, courts):
    return {(path["id"], spot["frame"]): (spot["x"], spot["y"]) for path in place_people(tracks, courts) if path["label"] == "player" for spot in path["spots"]}


def compare_speeds(root, settings=((2, 5), (3, 5), (3, 8), (4, 8), (4, 10), (5, 10))):
    library = root / "library"
    clips = [play["path"] for play in json.loads((library / "plays.json").read_text())]
    chosen, _ = split_clips(clips, check_clips(root))
    found = {setting: {"errors": [], "slow": [], "moved": [], "read": 0, "lost": 0} for setting in settings}
    for clip in chosen:
        name = Path(clip).with_suffix(".json")
        boxes, tracks = load_boxes(library / "boxes" / name), load_tracks(library / "teams" / name)
        points, slow = load_court(library / "court" / name)
        before = player_spots(tracks, slow)
        for (every, reach), totals in found.items():
            fast = fast_courts(points, boxes, every, reach)
            skipped = sorted(set(slow) - set(frames_to_read(sorted(slow), every)))
            after = player_spots(tracks, fast)
            totals["errors"] += point_errors(points, fast, skipped)
            totals["slow"] += point_errors(points, slow, skipped)
            totals["moved"] += [float(np.hypot(before[key][0] - after[key][0], before[key][1] - after[key][1])) for key in before.keys() & after.keys()]
            totals["read"] += sum(matrix is not None for matrix in slow.values())
            totals["lost"] += sum(slow[frame] is not None and fast[frame] is None for frame in slow)
    print(f"Court on fewer frames, on {len(chosen)} library clips that are not in the 20")
    for (every, reach), totals in found.items():
        error, slow, moved = (np.percentile(totals[key], [50, 90]) for key in ("errors", "slow", "moved"))
        print(f"  every {every}, smoothed over {reach}: on skipped frames {error[0]:.2f} ft typical and {error[1]:.2f} worst 10% (slow {slow[0]:.2f} and {slow[1]:.2f}), players moved {moved[0]:.2f} and {moved[1]:.2f} ft, {totals['lost']} of {totals['read']} read frames lost")


def save_fast_courts(pictures, root, folder):
    for name in dict.fromkeys(Path(p["game"]) / f"{p['clip']}.json" for p in pictures):
        points, _ = load_court(root / "court" / name)
        save_court(points, fast_courts(points, load_boxes(root / "boxes" / name), FAST_EVERY, FAST_REACH), root / folder / name)


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["click", "report", "joins", "speeds"])
    parser.add_argument("--set", default="main", choices=["main", "outside", "building", "confirm"])
    parser.add_argument("--tracks", default="tracks", choices=["tracks", "teams"])
    parser.add_argument("--fast", action="store_true")
    args = parser.parse_args()
    if args.action == "speeds":
        compare_speeds(root)
        return

    folder = root / "check"
    pictures = json.loads((folder / f"{args.set}_pictures.json").read_text())
    if args.action == "joins":
        names = dict.fromkeys(Path(p["game"]) / f"{p['clip']}.json" for p in pictures if p["group"] != "practice")
        join_report(names, root, folder / "joins" / args.set)
        return
    answers_file = folder / f"{args.set}_answers.json"
    if args.action == "click":
        ClickTool(pictures, root / "clips", answers_file).root.mainloop()
        return
    answers = load_answers(answers_file)
    questions = list_questions(pictures)
    if len(answers) < len(questions):
        raise SystemExit(f"{len(questions) - len(answers)} questions left. Run the click tool first.")
    scored = [i for i, p in enumerate(pictures) if p["group"] != "practice"]
    kept = [a for (i, _), a in zip(questions, answers) if i in scored]
    pictures = [pictures[i] for i in scored]
    court = "check/fast_court" if args.fast else "court"
    if args.fast:
        save_fast_courts(pictures, root, court)
        print(f"Court read on every {FAST_EVERY}rd frame")
    typical, found, readable = report(pictures, kept, root, args.tracks, court)
    if args.set == "main":
        print(f"Limits: court error {typical:.2f} ft (max {MAX_ERROR}), players found {found:.1%} (min {MIN_FOUND:.0%}), readable clips {readable} (min {MIN_READABLE})")
        print(f"Result: {verdict(typical, found, readable)}")


if __name__ == "__main__":
    main()
