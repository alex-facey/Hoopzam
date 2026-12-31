# ranks the library for one clip
# turns piece scores into a list of clips a person can use
import argparse
import json
import time
from contextlib import closing
from pathlib import Path

import numpy as np

from hoopzam.core import match
from hoopzam.core.clips import data_dir
from hoopzam.core.cut import cut_clip
from hoopzam.core.db import connect, load_pieces

SPLIT_SEED = 8
TUNING_CLIPS = 100
TEST_CLIPS = 200
SAME_FOOTAGE_FEET = 4.5


def make_library(pieces):
    grids = [match.to_grid(piece) for piece in pieces]
    return {
        "pieces": pieces,
        "grids": np.stack([grid for grid, _ in grids]),
        "ids": [ids for _, ids in grids],
    }


def load_library(db_file):
    if not Path(db_file).exists():
        raise SystemExit(f"no database at {db_file}. Build it with: python -m hoopzam.core.db")
    with closing(connect(db_file)) as db:
        return make_library(load_pieces(db))


def seconds(piece):
    return piece["start_frame"] / piece["fps"], piece["end_frame"] / piece["fps"]

# spots the same moment saved under another name
# without it a play would match itself and look like a great result
def same_footage(clip, other, score, flipped):
    return clip.split("/")[0] == other.split("/")[0] and not flipped and score < SAME_FOOTAGE_FEET

# keeps only each clips closest piece
# overlapping pieces would fill the results with one clip
def search(queries, library, top=5, exclude=None, missing=match.MISSING_FEET):
    best = {}
    for query in queries:
        grid, ids = match.to_grid(query)
        scores, flipped, columns = match.compare(grid, library["grids"], missing)
        for i, piece in enumerate(library["pieces"]):
            clip = piece["clip"]
            if clip != exclude and (clip not in best or scores[i] < best[clip]["score"]):
                best[clip] = {"score": float(scores[i]), "flipped": bool(flipped[i]), "columns": columns[i], "index": i, "query": query, "grid": grid, "ids": ids}
    if exclude:
        best = {clip: found for clip, found in best.items() if not same_footage(exclude, clip, found["score"], found["flipped"])}
    results = []
    for clip, found in sorted(best.items(), key=lambda item: item[1]["score"])[:top]:
        i = found["index"]
        query_start, query_end = seconds(found["query"])
        start, end = seconds(library["pieces"][i])
        results.append({
            "clip": clip,
            "score": found["score"],
            "flipped": found["flipped"],
            "query_start": query_start,
            "query_end": query_end,
            "start": start,
            "end": end,
            "pairs": match.matched_pairs(found["grid"], found["ids"], library["grids"][i], library["ids"][i], found["flipped"], found["columns"], missing),
        })
    return results


def search_clip(library, clip, top=5):
    queries = [piece for piece in library["pieces"] if piece["clip"] == clip]
    return search(queries, library, top, exclude=clip)


def part_frames(positions, start, end, seconds=5.0):
    fps, step = positions["fps"], positions["step"]
    first = round(start * fps / step) * step
    return first, first + max(round(seconds * fps), round((end - start) * fps / step) * step)


def cut_queries(positions, clip, part=None):
    return [
        {
            "clip": clip, "fps": positions["fps"], "step": positions["step"], "start_frame": play["start"], "end_frame": play["end"],
            "paths": [{**path, "spots": [[spot["frame"], spot["x"], spot["y"], int(spot["filled"])] for spot in path["spots"]]} for path in play["paths"]],
        }
        for play in cut_clip(positions, part=part)
    ]


def blur(grid, rng, feet):
    spread = 0.6 * feet
    noisy = grid + rng.normal(0, spread, (len(grid), 1, 2)) + rng.normal(0, spread, grid.shape)
    for row in range(len(grid)):
        length = rng.integers(0, int(0.4 * grid.shape[1]) + 1)
        start = rng.integers(0, grid.shape[1] - length + 1)
        noisy[row, start:start + length] = np.nan
    noisy[rng.integers(len(grid))] = np.nan
    return noisy.astype(np.float32)


def split_clips(clips, scoring_only=()):
    usable = sorted(set(clips) - set(scoring_only))
    shuffled = [usable[i] for i in np.random.default_rng(SPLIT_SEED).permutation(len(usable))]
    return shuffled[:TUNING_CLIPS], shuffled[TUNING_CLIPS:TUNING_CLIPS + TEST_CLIPS]


def check_clips(root):
    file = Path(root) / "check" / "main_pictures.json"
    if not file.exists():
        raise SystemExit(f"cannot find {file}, so the step 5 clips cannot be left out")
    return {f"{row['game']}/{row['clip']}.mp4" for row in json.loads(file.read_text())}


def rank_of(clip, scores, clips):
    best = {}
    for name, score in zip(clips, scores):
        best[name] = min(score, best.get(name, np.inf))
    return 1 + sum(score < best[clip] for score in best.values())

# blurs a play and checks it can find itself
# catches a broken matcher but says nothing about how good real matches are
def self_test(library, queries, feet, missing=match.MISSING_FEET, seed=0):
    rng = np.random.default_rng(seed)
    clips = [piece["clip"] for piece in library["pieces"]]
    ranks = []
    for clip in queries:
        own = [i for i, name in enumerate(clips) if name == clip]
        grid = blur(library["grids"][rng.choice(own)], rng, feet)
        scores = match.compare(grid, library["grids"], missing)[0]
        ranks.append(rank_of(clip, scores, clips))
    ranks = np.array(ranks)
    total = len(set(clips))
    return {
        "queries": len(ranks),
        "clips": total,
        "top1": float((ranks == 1).mean()),
        "top5": float((ranks <= 5).mean()),
        "random_top1": 1 / total,
        "random_top5": 5 / total,
    }


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("clip", nargs="?")
    parser.add_argument("--db", default=root / "library.db")
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--tuning", action="store_true")
    parser.add_argument("--blur", type=float, nargs="+", default=[2.0, 4.0, 6.0])
    parser.add_argument("--missing", type=float, default=match.MISSING_FEET)
    args = parser.parse_args()
    if not args.clip and not args.self_test:
        parser.error("give a clip to search with, or --self-test")

    started = time.perf_counter()
    library = load_library(args.db)
    loaded = time.perf_counter()

    if args.self_test:
        tuning, test = split_clips([piece["clip"] for piece in library["pieces"]], check_clips(root))
        queries = tuning if args.tuning else test
        print(f"self-test on {len(queries)} {'tuning' if args.tuning else 'held-out'} clips, missing cost {args.missing:g} ft")
        for feet in args.blur:
            got = self_test(library, queries, feet, args.missing)
            print(f"  blur {feet:g} ft: top 1 {got['top1']:.1%}, top 5 {got['top5']:.1%}")
        print(f"  random picks: top 1 {got['random_top1']:.1%}, top 5 {got['random_top5']:.1%} of {got['clips']} clips")
        return

    results = search_clip(library, args.clip, args.top)
    finished = time.perf_counter()
    if not results:
        print(f"no plays for {args.clip}")
        return
    for place, found in enumerate(results, start=1):
        mirrored = ", mirrored" if found["flipped"] else ""
        print(f"{place}. {found['clip']}  {found['score']:.2f} ft{mirrored}")
        print(f"   your clip {found['query_start']:.1f}s to {found['query_end']:.1f}s, match {found['start']:.1f}s to {found['end']:.1f}s, {len(found['pairs'])} players paired")
    print(f"loaded the library in {loaded - started:.1f}s, searched in {finished - loaded:.1f}s")


if __name__ == "__main__":
    main()
