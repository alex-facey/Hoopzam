# cleans an uploaded clip, then runs the tracking on it, one upload at a time
# library clips are aleady clean, but an upload can have black borders , pauses or camera chanegs that would break the tracking
import argparse
import gc
import json
import queue
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import cv2
import numpy as np

from hoopzam.checks.tracking_check import is_readable
from hoopzam.core.clips import data_dir
from hoopzam.core.search import cut_queries
from hoopzam.pipeline import court, detect
from hoopzam.pipeline.positions import place_people
from hoopzam.pipeline.teams import read_jerseys, split_teams
from hoopzam.pipeline.track import save_tracks, track_clip

SHORTEST, LONGEST = 5.0, 30.0
SIZE = (1280, 720)
LOOK_FPS = 15
BLACK = 24
CAMERA_CHANGE = 0.27
STILL = 0.7
STILL_SECONDS = 0.5
FIRST_LOOKS = 5
STEPS = ("court", "players")
NO_COURT = "Hoopzam couldn't read the court in this clip. It needs the normal TV view from the side, with the lines of one half in sight. Close-ups, replays and other camera angles don't work."
STOPPED = "Hoopzam stopped before this clip was finished. If your computer is low on memory, close a few programs, then upload it again."
CLOSED = "Hoopzam was closed before this clip was finished. Upload it again."


class Unusable(Exception):
    pass


def video_seconds(video):
    command = ["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries", "stream=codec_type:format=duration", "-of", "json", str(video)]
    try:
        answer = subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        raise Unusable("Hoopzam needs ffmpeg to open uploads, and it isn't installed on this computer.") from None
    found = json.loads(answer.stdout or "{}")
    try:
        seconds = float(found["format"]["duration"])
    except (KeyError, ValueError):
        seconds = 0.0
    if not found.get("streams") or seconds <= 0:
        raise Unusable("This file isn't a video Hoopzam can open. Try an MP4 or MOV.")
    return seconds


def check_length(seconds):
    if seconds < SHORTEST:
        raise Unusable(f"This clip is {seconds:.1f} seconds long. Hoopzam compares 5 seconds at a time, so it needs at least 5.")
    if seconds > LONGEST:
        raise Unusable(f"This clip is {seconds:.0f} seconds long. Trim it to one play, {LONGEST:.0f} seconds at most, and upload it again.")


def middle_run(lit):
    middle = len(lit) // 2
    if not lit[middle]:
        raise Unusable("The picture in this video is black, so there is nothing to follow.")
    dark = np.flatnonzero(~lit)
    before, after = dark[dark < middle], dark[dark > middle]
    return (int(before[-1]) + 1 if len(before) else 0), (int(after[0]) if len(after) else len(lit))


def lit_area(brightest, share=0.3):
    lit = brightest > BLACK
    top, bottom = middle_run(lit.mean(axis=1) >= share)
    left, right = middle_run(lit[top:bottom].mean(axis=0) >= share)
    return left, top, (right - left) // 2 * 2, (bottom - top) // 2 * 2


def picture_area(video, looks=16):
    capture = cv2.VideoCapture(str(video))
    brightest = None
    for frame in np.linspace(0, max(0, capture.get(cv2.CAP_PROP_FRAME_COUNT) - 2), looks).astype(int):
        capture.set(cv2.CAP_PROP_POS_FRAMES, int(frame))
        ok, image = capture.read()
        if ok:
            grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            brightest = grey if brightest is None else np.maximum(brightest, grey)
    fps = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    if brightest is None:
        raise Unusable("This file isn't a video Hoopzam can open. Try an MP4 or MOV.")
    return lit_area(brightest), brightest.shape[::-1], 60 if fps > 45 else 30


def small_pictures(video, area):
    left, top, width, height = area
    shape = f"crop={width}:{height}:{left}:{top},fps={LOOK_FPS},scale=160:90"
    command = ["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:V:0", "-vf", shape, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(command, capture_output=True).stdout
    return np.frombuffer(raw[:len(raw) // 43200 * 43200], np.uint8).reshape(-1, 90, 160, 3)


def colour_counts(picture):
    lab = cv2.cvtColor(picture, cv2.COLOR_BGR2LAB)
    bands = [cv2.calcHist([lab[top:top + 30]], [0, 1, 2], None, [6, 8, 8], [0, 256, 64, 192, 64, 192]).ravel() for top in (0, 30, 60)]
    return np.concatenate(bands) / (160 * 90)

# compares the colours just before and after each moment
# a new camera changes the colours a lot and they stay changed, using the middle value of 5 pictures on each side stops a quick flash from looking like a camera change
def camera_changes(pictures, reach=5):
    counts = np.array([colour_counts(picture) for picture in pictures])
    changes = np.zeros(len(counts))
    for i in range(1, len(counts)):
        before, after = np.median(counts[max(0, i - reach):i], axis=0), np.median(counts[i:i + reach], axis=0)
        changes[i] = np.abs(before - after).sum() / 2
    return changes


def runs(kept):
    edges = np.flatnonzero(np.diff(np.concatenate([[0], np.asarray(kept, dtype=int), [0]])))
    return [(int(start), int(end)) for start, end in zip(edges[::2], edges[1::2])]


def find_parts(pictures):
    kept = camera_changes(pictures) < CAMERA_CHANGE
    motion = np.array([cv2.absdiff(a, b).mean() for a, b in zip(pictures, pictures[1:])])
    for start, end in runs(motion < STILL):
        if end - start >= STILL_SECONDS * LOOK_FPS:
            kept[start:end + 1] = False
    parts = [(start / LOOK_FPS, end / LOOK_FPS) for start, end in runs(kept)]
    return sorted(parts, key=lambda part: part[0] - part[1])


def usable_parts(parts):
    longest = parts[0][1] - parts[0][0] if parts else 0.0
    if longest < SHORTEST:
        raise Unusable(f"The longest stretch without a camera change or a pause is {longest:.1f} seconds, and Hoopzam needs at least 5.")
    return [part for part in parts if part[1] - part[0] >= SHORTEST]


def save_part(video, area, fps, part, out_file):
    left, top, width, height = area
    fit = f"scale={SIZE[0]}:{SIZE[1]}"
    if abs(width / height - 16 / 9) > 0.06:
        fit += f":force_original_aspect_ratio=decrease,pad={SIZE[0]}:{SIZE[1]}:-1:-1"
    command = [
        "ffmpeg", "-y", "-v", "error", "-ss", f"{part[0]:.3f}", "-t", f"{part[1] - part[0]:.3f}", "-i", str(video), "-map", "0:V:0",
        "-vf", f"crop={width}:{height}:{left}:{top},fps={fps},{fit},setsar=1", "-an", "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_file),
    ]
    subprocess.run(command, check=True)


def tracked_frames(video):
    capture = cv2.VideoCapture(str(video))
    fps, count = capture.get(cv2.CAP_PROP_FPS), int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    capture.release()
    step = detect.frame_step(fps, LOOK_FPS)
    return list(range(0, count, step)), fps, step


def read_court(model, video, every, reach, tell):
    frames, fps, step = tracked_frames(video)
    wanted = court.frames_to_read(frames, every)
    first = [wanted[i] for i in np.linspace(0, len(wanted) - 1, FIRST_LOOKS + 2).astype(int)[1:-1]]
    found = court.read_points(model, video, first, lambda done: tell("court", done, len(wanted)))
    # gives up if most of the first 5 test frames cant be read
    # reading the court is slow , a quick test first means a close up is turned down early, without waiting minutes for a bad result
    if sum(court.fit_court(points) is not None for points in found.values()) <= FIRST_LOOKS / 2:
        return None
    rest = sorted(set(wanted) - set(first))
    found |= court.read_points(model, video, rest, lambda done: tell("court", len(first) + done, len(wanted)))
    fits = [court.fit_court(found.get(frame, [])) for frame in frames]
    courts = dict(zip(frames, court.smooth_fits(frames, fits, reach)))
    return found if is_readable(courts, fps, step) else None


def court_step(folder, every, reach, tell):
    started = time.perf_counter()
    video, clip = folder / "original", folder / "clip.mp4"
    tell("clean")
    length = video_seconds(video)
    check_length(length)
    area, size, fps = picture_area(video)
    parts = usable_parts(find_parts(small_pictures(video, area)))
    save_part(video, area, fps, parts[0], clip)
    cleaned = time.perf_counter()
    tell("court")
    model = court.load_model(data_dir() / "models" / "court" / "checkpoint_best_total.pth")
    for number, part in enumerate(parts):
        if number:
            save_part(video, area, fps, part, clip)
        found = read_court(model, clip, every, reach, tell)
        if found:
            break
    else:
        raise Unusable(NO_COURT)
    (folder / "points.json").write_text(json.dumps(found))
    finished = time.perf_counter()
    return {
        "length": round(length, 1), "start": round(part[0], 1), "end": round(part[1], 1), "cropped": area[2] < 0.98 * size[0] or area[3] < 0.98 * size[1],
        "times": {"clean": round(cleaned - started, 1), "court": round(finished - cleaned, 1)},
    }


def players_step(folder, reach, tell):
    started = time.perf_counter()
    clip = folder / "clip.mp4"
    found = {int(frame): points for frame, points in json.loads((folder / "points.json").read_text()).items()}
    tell("players")
    model = detect.load_model(data_dir() / "models" / "detector" / "checkpoint_best_total.pth")
    total = len(tracked_frames(clip)[0])
    boxes = detect.detect_clip(model, clip, 0.4, LOOK_FPS, lambda done: tell("players", done, total))
    del model
    gc.collect()
    detected = time.perf_counter()
    tell("paths")
    courts = court.map_clip(found, boxes, reach)
    tracks = track_clip(boxes)
    jerseys, floor = read_jerseys(clip, tracks["people"])
    teams = split_teams(tracks, jerseys, floor, courts)
    positions = {"fps": teams["fps"], "step": teams["step"], "teams": teams["teams"], "people": place_people(teams, courts)}
    detect.save_boxes(boxes, folder / "boxes.json")
    court.save_court(found, courts, folder / "court.json")
    save_tracks(teams, folder / "teams.json")
    save_tracks(positions, folder / "positions.json")
    finished = time.perf_counter()
    return {
        "seconds": round(total / LOOK_FPS, 1), "searchable": bool(cut_queries(positions, folder.name)),
        "times": {"players": round(detected - started, 1), "paths": round(finished - detected, 1)},
    }

# runs the court step or the player step as its own separate program
# both AI models use a lot of memory, when a program end windows gets all of its memory back so the two models are never loaded together
def run_step(folder, step, every, reach, tell):
    command = [sys.executable, "-u", "-m", "hoopzam.pipeline.upload", str(folder), "--step", step, "--every", str(every), "--reach", str(reach)]
    result = None
    with open(folder / "log.txt", "a", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8", cwd=Path(__file__).resolve().parents[2])
        with process:
            for line in process.stdout:
                if not line.startswith("@"):
                    log.write(line)
                    continue
                message = json.loads(line[1:])
                if "problem" in message:
                    raise Unusable(message["problem"])
                if "result" in message:
                    result = message["result"]
                else:
                    tell(**message)
    if result is None:
        raise Unusable(STOPPED)
    return result


def process_upload(folder, tell, every=court.FAST_EVERY, reach=court.FAST_REACH):
    result, times = {}, {}
    started = time.perf_counter()
    for step in STEPS:
        answer = run_step(folder, step, every, reach, tell)
        times |= answer.pop("times")
        result |= answer
    return {**result, "times": {**times, "total": round(time.perf_counter() - started, 1)}}


class Uploads:
    def __init__(self, folder, process=process_upload):
        self.folder, self.process = Path(folder), process
        self.known = {}
        self.waiting = queue.Queue()
        for file in self.folder.glob("*/upload.json"):
            upload = json.loads(file.read_text(encoding="utf-8"))
            if upload["state"] in ("waiting", "working"):
                upload |= {"state": "failed", "problem": CLOSED}
            self.known[file.parent.name] = upload
        threading.Thread(target=self.work, daemon=True).start()

    def add(self, name, chunks):
        number = uuid.uuid4().hex[:12]
        folder = self.folder / number
        folder.mkdir(parents=True)
        with open(folder / "original", "wb") as file:
            for chunk in chunks:
                file.write(chunk)
        self.known[number] = {"id": number, "name": name, "state": "waiting"}
        self.save(number)
        self.waiting.put(number)
        return number

    def save(self, number):
        (self.folder / number / "upload.json").write_text(json.dumps(self.known[number]), encoding="utf-8")

    def change(self, number, **news):
        self.known[number] = {**self.known[number], **news}

    def work(self):
        while True:
            self.run(self.waiting.get())

    def run(self, number):
        self.change(number, state="working", stage="clean", done=0, total=0)
        try:
            result = self.process(self.folder / number, lambda **progress: self.change(number, **progress))
        except Unusable as problem:
            self.change(number, state="failed", problem=str(problem))
        except Exception as error:
            print(f"upload {number} failed: {error!r}", flush=True)
            self.change(number, state="failed", problem=STOPPED)
        else:
            self.change(number, state="done", **result)
        self.save(number)


def say(**message):
    print("@" + json.dumps(message), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--step", choices=STEPS)
    parser.add_argument("--every", type=int, default=court.FAST_EVERY)
    parser.add_argument("--reach", type=int, default=court.FAST_REACH)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    def tell(stage, done=0, total=0):
        say(stage=stage, done=done, total=total)

    if args.step:
        try:
            result = court_step(args.path, args.every, args.reach, tell) if args.step == "court" else players_step(args.path, args.reach, tell)
        except Unusable as problem:
            say(problem=str(problem))
        else:
            say(result=result)
        return
    if not args.out:
        parser.error("give a folder for the results with --out")
    args.out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.path, args.out / "original")
    try:
        print(json.dumps(process_upload(args.out.resolve(), lambda **message: None, args.every, args.reach)))
    except Unusable as problem:
        print(problem)


if __name__ == "__main__":
    main()
