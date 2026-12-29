# compares the apps tracking with the answers I gave by hand clicking points on the court
# matching only works if the positions are accurate
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from hoopzam.core.clips import data_dir
from hoopzam.pipeline.court import LENGTH, WIDTH, convert, load_court
from hoopzam.pipeline.preview import court_lines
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
def broken_paths(tracks, people, width=1280, height=720, edge=15, slack=3):
    on_court = {p["id"] for p in people}
    shots = {}
    for path in tracks["people"]:
        frames = [p["frame"] for p in path["points"]]
        first, last = shots.get(path["shot"], (frames[0], frames[-1]))
        shots[path["shot"]] = min(first, frames[0]), max(last, frames[-1])
    total = broken = 0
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
                broken += 1
                break
    return broken, total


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


def score(pictures, answers, root):
    given = dict(zip(list_questions(pictures), answers))
    rows, counts, clips = [], [], {}
    for i, picture in enumerate(pictures):
        name = Path(picture["game"]) / f"{picture['clip']}.json"
        if name not in clips:
            _, courts = load_court(root / "court" / name)
            tracks = load_tracks(root / "tracks" / name)
            people = json.loads((root / "positions" / name).read_text())["people"]
            clips[name] = {"courts": courts, "tracks": tracks, "people": people, "game": picture["game"], "clip": picture["clip"], "fast": picture["fast"]}
        clip = clips[name]
        matrix = clip["courts"].get(picture["frame"])
        rows += court_errors(picture, [given[i, spot] for spot in picture["spots"]], matrix)
        if given[i, "count"] is not None:
            counts.append({"seen": given[i, "count"], "app": players_at(clip["people"], picture["frame"]), "read": matrix is not None, "game": picture["game"]})
    return rows, counts, list(clips.values())


def report(pictures, answers, root):
    rows, counts, clips = score(pictures, answers, root)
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


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["click", "report"])
    parser.add_argument("--set", default="main", choices=["main", "outside"])
    args = parser.parse_args()

    folder = root / "check"
    pictures = json.loads((folder / f"{args.set}_pictures.json").read_text())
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
    typical, found, readable = report([pictures[i] for i in scored], kept, root)
    if args.set == "main":
        print(f"Limits: court error {typical:.2f} ft (max {MAX_ERROR}), players found {found:.1%} (min {MIN_FOUND:.0%}), readable clips {readable} (min {MIN_READABLE})")
        print(f"Result: {verdict(typical, found, readable)}")


if __name__ == "__main__":
    main()
