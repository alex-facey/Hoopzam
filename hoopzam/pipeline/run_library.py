# runs the whole pipeline on every clip of three games
# hundreds of lips are too slow for my laptop so it rusns on kaggles free GPU
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

import numpy as np

from hoopzam.core.clips import is_free_throw, load_plays, read_labels
from hoopzam.pipeline import court, detect
from hoopzam.pipeline.positions import place_people
from hoopzam.pipeline.teams import game_colours, read_jerseys, split_teams
from hoopzam.pipeline.track import save_tracks, track_clip

GAMES = ["bkn-vs-det-0022400861", "bos-vs-was-0022401217", "phx-vs-den-0022400402"]
CLIPS_REPO = "GabrieleGiudici/BARD"
LABELS_URL = "https://raw.githubusercontent.com/GabrieleGiudic/BARD/master/"
STAGES = ("boxes", "court", "tracks", "teams", "positions")
TEST_CLIPS = [
    "bkn-vs-det-0022400861/25.mp4",
    "bkn-vs-det-0022400861/34.mp4",
    "bos-vs-was-0022401217/135.mp4",
]
AVERAGE_FRAMES = 141
MOST_HOURS = 10.0


def result_file(results, stage, clip):
    return Path(results) / stage / Path(clip).with_suffix(".json")


def is_done(results, clip):
    return result_file(results, "positions", clip).exists()


def done_clips(results):
    folder = Path(results) / "positions"
    return sorted(file.relative_to(folder).with_suffix(".mp4").as_posix() for file in folder.glob("*/*.json"))


def read_lines(results, pattern):
    lines = []
    for file in sorted(Path(results).glob(pattern)):
        lines += [json.loads(line) for line in file.read_text().splitlines() if line]
    return lines


def add_line(file, row):
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "a") as f:
        f.write(json.dumps(row) + "\n")


def failed_clips(results):
    return {row["clip"] for row in read_lines(results, "failed_*.txt")}


def current_file(results, worker):
    return Path(results) / f"current_{worker}"


def process_clip(detector, court_model, clips_dir, labels_dir, results, clip):
    video = Path(clips_dir) / clip
    boxes = detect.detect_clip(detector, video, 0.4, 15)
    if not boxes["frames"]:
        raise ValueError("no frames could be read")
    detect.save_boxes(boxes, result_file(results, "boxes", clip))
    found = court.read_points(court_model, video, [f["frame"] for f in boxes["frames"]])
    courts = court.map_clip(found, boxes)
    court.save_court(found, courts, result_file(results, "court", clip))
    tracks = track_clip(boxes)
    save_tracks(tracks, result_file(results, "tracks", clip))
    jerseys, floor = read_jerseys(video, tracks["people"])
    teams = split_teams(tracks, jerseys, floor, courts, game_colours(labels_dir, Path(clip).parent.name))
    save_tracks(teams, result_file(results, "teams", clip))
    positions = {"fps": teams["fps"], "step": teams["step"], "teams": teams["teams"], "people": place_people(teams, courts)}
    # writes to a temporary file thenr enames it
    # this file marks a clip as done so a crash halfway must not leave a half written one behind
    out_file = result_file(results, "positions", clip)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    spare = out_file.with_suffix(".tmp")
    spare.write_text(json.dumps(positions))
    spare.replace(out_file)
    return len(boxes["frames"])


def run_clips(clips, process, results, worker, deadline, clock=time.time):
    failed = failed_clips(results)
    todo = [clip for clip in clips if not is_done(results, clip) and clip not in failed]
    longest = 0.0
    for number, clip in enumerate(todo, start=1):
        # stops if next clip might not finish in time 
        # kaggle cuts off long runs and stopping early leaves time to pack the results
        if clock() + longest > deadline:
            print(f"[{worker}] out of time with {len(todo) - number + 1} clips left", flush=True)
            break
        current_file(results, worker).parent.mkdir(parents=True, exist_ok=True)
        current_file(results, worker).write_text(clip)
        started = clock()
        try:
            frames = process(clip)
        except Exception as error:
            add_line(Path(results) / f"failed_{worker}.txt", {"clip": clip, "error": traceback.format_exc()})
            print(f"[{worker}] {number}/{len(todo)} {clip} FAILED: {error!r}", flush=True)
        else:
            seconds = clock() - started
            add_line(Path(results) / f"times_{worker}.txt", {"clip": clip, "seconds": seconds, "frames": frames})
            print(f"[{worker}] {number}/{len(todo)} {clip} done in {seconds:.1f}s", flush=True)
        longest = max(longest, clock() - started)
    current_file(results, worker).unlink(missing_ok=True)


def run_worker(args):
    work = Path(args.work)
    results = work / "results"
    detector = detect.load_model(find_checkpoint(args.models, "detector"))
    court_model = court.load_model(find_checkpoint(args.models, "court"))
    plays = json.loads((results / "plays.json").read_text())
    clips = [play["path"] for play in plays][args.worker :: args.workers]

    def process(clip):
        return process_clip(detector, court_model, work / "clips", work / "labels", results, clip)

    run_clips(clips, process, results, args.worker, args.deadline)


def gpu_count():
    import torch

    return torch.cuda.device_count()


def start_worker(args, worker, workers, gpus):
    command = [sys.executable, "-u", "-m", "hoopzam.pipeline.run_library", "--work", str(args.work), "--models", str(args.models), "--deadline", str(args.deadline), "--worker", str(worker), "--workers", str(workers)]
    env = dict(os.environ)
    if gpus:
        env["CUDA_VISIBLE_DEVICES"] = str(worker % gpus)
    return subprocess.Popen(command, env=env)


def run_workers(args, results, archive, workers, gpus, start=start_worker, wait=10, most_restarts=20):
    running = {worker: start(args, worker, workers, gpus) for worker in range(workers)}
    restarts = 0
    while running:
        time.sleep(wait)
        pack(results, archive)
        for worker, process in list(running.items()):
            code = process.poll()
            if code is None:
                if time.time() > args.deadline + 600:
                    process.kill()
                continue
            del running[worker]
            if code == 0:
                continue
            current = current_file(results, worker)
            print(f"[{worker}] stopped with exit code {code}", flush=True)
            if not current.exists():
                continue
            add_line(Path(results) / f"failed_{worker}.txt", {"clip": current.read_text(), "error": f"worker crashed with exit code {code}"})
            current.unlink()
            # marks the clip that crashed a worker as fialed and starts a new worker
            # one bad clip shouldnt stop the run or crash it again and again
            if restarts < most_restarts and time.time() < args.deadline:
                restarts += 1
                running[worker] = start(args, worker, workers, gpus)


def pack(results, archive, extras=()):
    results = Path(results)
    Path(archive).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "a", zipfile.ZIP_DEFLATED) as out:
        have = set(out.namelist())
        names = [result_file("", stage, clip).as_posix() for clip in done_clips(results) for stage in STAGES]
        names += [file.name for pattern in extras for file in results.glob(pattern)]
        for name in names:
            if name not in have:
                out.write(results / name, name)


def restore(previous, results):
    for archive in sorted(Path(previous).rglob("results.zip")):
        with zipfile.ZipFile(archive) as old:
            names = [name for name in old.namelist() if name.split("/")[0] in STAGES]
            old.extractall(results, members=names)
        print(f"restored {len(done_clips(results))} finished clips from {archive}")


def find_checkpoint(folder, kind):
    matches = sorted(Path(folder).rglob(f"models/{kind}/checkpoint_best_total.pth"))
    if not matches:
        raise SystemExit(f"no {kind} model under {folder}. Add the training notebook's output as an input.")
    return matches[0]


def fingerprint(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def download_labels(labels_dir, games):
    labels_dir = Path(labels_dir)
    labels_dir.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(LABELS_URL + "dataset/dataset_paths.csv", labels_dir / "dataset_paths.csv")
    for game in games:
        urllib.request.urlretrieve(f"{LABELS_URL}colors/{game}_color.json", labels_dir / f"{game}_color.json")


def wanted_clips(labels_file, games):
    return [play.path for game in games for play in read_labels(labels_file, game) if not is_free_throw(play)]


def download_clips(clips_dir, paths, tries=5):
    from huggingface_hub import snapshot_download

    for attempt in range(1, tries + 1):
        try:
            snapshot_download(CLIPS_REPO, repo_type="dataset", allow_patterns=paths, local_dir=str(clips_dir))
            return
        except Exception as error:
            print(f"download failed (try {attempt} of {tries}): {error!r}", flush=True)
            time.sleep(60 * attempt)


def list_plays(labels_file, clips_dir, games):
    plays = []
    for game in games:
        kept, dropped = load_plays(labels_file, clips_dir, game)
        plays += [{"path": play.path, "game": play.game, "actions": play.actions} for play in kept]
        print(f"{game}: {len(kept)} plays, dropped {dict(dropped)}", flush=True)
    return plays


def player_spots(positions):
    return [(spot["frame"], spot["x"], spot["y"]) for path in positions["people"] if path["label"] == "player" for spot in path["spots"]]


def summarize(results, clip, samples=30):
    loaded = {stage: json.loads(result_file(results, stage, clip).read_text()) for stage in STAGES}
    spots = sorted(player_spots(loaded["positions"]))
    picked = [spots[i] for i in np.linspace(0, len(spots) - 1, min(samples, len(spots))).astype(int)]
    return {
        "frames": len(loaded["boxes"]["frames"]),
        "boxes": sum(len(frame["boxes"]) for frame in loaded["boxes"]["frames"]),
        "court": sum(row["matrix"] is not None for row in loaded["court"]),
        "paths": sum(path["label"] == "player" for path in loaded["teams"]["people"]),
        "teams": [team["colour"] for team in loaded["teams"]["teams"]],
        "spots": [list(spot) for spot in picked],
    }


def compare(expected, results, clip):
    got = summarize(results, clip)
    spots = player_spots(json.loads(result_file(results, "positions", clip).read_text()))
    gaps = []
    for frame, x, y in expected["spots"]:
        near = [np.hypot(x - a, y - b) for f, a, b in spots if f == frame]
        gaps.append(min(near) if near else np.inf)
    close = float(np.mean(np.array(gaps) <= 1.0)) if gaps else 1.0
    checks = {
        "frames": got["frames"] == expected["frames"],
        "boxes": abs(got["boxes"] - expected["boxes"]) <= 0.05 * expected["boxes"],
        "court": abs(got["court"] - expected["court"]) <= max(3, 0.03 * expected["frames"]),
        "paths": abs(got["paths"] - expected["paths"]) <= 2,
        "teams": got["teams"] == expected["teams"],
        "spots": close >= 0.9,
    }
    text = ", ".join(f"{name} {got[name]} vs {expected[name]}" for name in ("frames", "boxes", "court", "paths", "teams"))
    typical = float(np.median(gaps)) if gaps else 0.0
    text += f", {close:.0%} of players within 1 ft (typical {typical:.2f} ft)"
    return [name for name, ok in checks.items() if not ok], text


def estimate_hours(clips, seconds_per_frame, workers, download_seconds_per_clip):
    return clips * (download_seconds_per_clip + AVERAGE_FRAMES * seconds_per_frame / workers) / 3600


def check_test(args, results, workers, download_seconds, models):
    reference = json.loads(Path(args.reference).read_text())
    problems = []
    for kind, file in models.items():
        if fingerprint(file) != reference["models"][kind]:
            problems.append(f"the {kind} model is not the same file as on the laptop")
    for clip in TEST_CLIPS:
        if not is_done(results, clip):
            problems.append(f"{clip} did not finish")
            continue
        wrong, text = compare(reference["clips"][clip], results, clip)
        print(f"{clip}: {text}")
        if wrong:
            problems.append(f"{clip} differs in {', '.join(wrong)}")
    times = read_lines(results, "times_*.txt")
    if times:
        rate = sum(t["seconds"] for t in times) / sum(t["frames"] for t in times)
        clips = len(wanted_clips(Path(args.work) / "labels" / "dataset_paths.csv", GAMES))
        hours = estimate_hours(clips, rate, workers, download_seconds / len(TEST_CLIPS))
        fits = "fits in one run" if hours <= MOST_HOURS else "WILL NOT FIT in one run"
        print(f"{rate:.2f} s per frame on each GPU. About {clips} clips on {workers} GPUs: {hours:.1f} hours, {fits}.")
    for problem in problems:
        print(f"PROBLEM: {problem}")
    print("TEST FAILED" if problems else "TEST PASSED")
    return not problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--deadline", type=float, default=time.time() + 11 * 3600)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--worker", type=int)
    parser.add_argument("--workers", type=int)
    args = parser.parse_args()

    if args.worker is not None:
        run_worker(args)
        return

    results = args.work / "results"
    archive = args.zip or args.work / "results.zip"
    if args.test:
        shutil.rmtree(results, ignore_errors=True)
        archive.unlink(missing_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    for old in [*results.glob("failed_*.txt"), *results.glob("current_*")]:
        old.unlink()
    models = {kind: find_checkpoint(args.models, kind) for kind in ("detector", "court")}
    gpus = gpu_count()
    workers = args.workers or max(1, gpus)
    print(f"{gpus} GPUs, {workers} workers, models: {', '.join(str(file) for file in models.values())}", flush=True)
    if args.previous:
        restore(args.previous, results)

    games = sorted({clip.split("/")[0] for clip in TEST_CLIPS}) if args.test else GAMES
    labels = args.work / "labels" / "dataset_paths.csv"
    download_labels(labels.parent, GAMES)
    started = time.time()
    download_clips(args.work / "clips", TEST_CLIPS if args.test else wanted_clips(labels, games))
    download_seconds = time.time() - started
    print(f"downloaded in {download_seconds / 60:.1f} minutes", flush=True)
    plays = [{"path": clip} for clip in TEST_CLIPS] if args.test else list_plays(labels, args.work / "clips", games)
    if not plays:
        raise SystemExit("no clips to run")
    (results / "plays.json").write_text(json.dumps(plays))

    run_workers(args, results, archive, workers, gpus)

    paths = [play["path"] for play in plays]
    finished = sum(is_done(results, clip) for clip in paths)
    failed = failed_clips(results)
    summary = {"clips": len(paths), "finished": finished, "failed": len(failed), "left": len(paths) - finished - len(failed)}
    (results / "summary.json").write_text(json.dumps(summary))
    pack(results, archive, extras=("plays.json", "summary.json", "failed_*.txt", "times_*.txt"))
    print(f"{finished} of {len(paths)} clips finished, {len(failed)} failed, {summary['left']} not started. Saved {archive}")
    if args.test and not check_test(args, results, workers, download_seconds, models):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
