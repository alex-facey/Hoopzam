# compares hoopzam against SigLIP and random picks
# the self test only showed a pllay can find itself this test shows wether the matches are good or not
import argparse
import json
import subprocess
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

from hoopzam.checks.tracking_check import load_answers, save_answers
from hoopzam.core import match
from hoopzam.core.clips import data_dir
from hoopzam.core.search import check_clips, load_library, search, seconds, split_clips
from hoopzam.pipeline.preview import read_frames

SEED = 9
PLAYS_PER_GAME = 5
TOP = 3
FRAMES_PER_PIECE = 5
SIGLIP = "vit_base_patch16_siglip_224.webli"
METHODS = ("Hoopzam", "SigLIP", "Random")
STEP_8_SEARCHES = {
    "bkn-vs-det-0022400861/195.mp4",
    "bos-vs-was-0022401217/218.mp4",
    "phx-vs-den-0022400402/44.mp4",
}

PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Hoopzam judging</title>
<style>
  body { margin: 0; min-height: 100vh; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px; background: #14161a; color: #f2f2f2; font: 18px "Segoe UI", sans-serif; }
  h1 { margin: 0; font-size: 34px; }
  video { width: 100vw; max-height: 70vh; background: #000; }
  .names { width: 100vw; display: flex; color: #a9b0ba; }
  .names span { flex: 1; text-align: center; }
  button { margin: 0 6px; padding: 12px 30px; border: 2px solid #4a515c; border-radius: 8px; background: #23272e; color: inherit; font: inherit; cursor: pointer; }
  button.chosen { border-color: #ffb347; }
  button:disabled { opacity: .4; cursor: default; }
  #progress { color: #a9b0ba; }
</style>
<h1 id="question">Same action?</h1>
<div id="judging">
  <video id="video" autoplay loop muted playsinline></video>
  <div class="names"><span>My clip</span><span>Result</span></div>
</div>
<div>
  <button id="back">Back</button>
  <button id="yes">Yes (Y)</button>
  <button id="no">No (N)</button>
</div>
<div id="progress"></div>
<script>
  const el = id => document.getElementById(id);
  let total = 0, answers = {}, current = 0, ready = false;

  async function show() {
    ready = false;
    const done = current >= total;
    el("question").textContent = done ? "All done, thank you! Everything is saved." : "Same action?";
    el("judging").hidden = done;
    el("back").disabled = current === 0;
    el("yes").disabled = el("no").disabled = true;
    el("yes").classList.toggle("chosen", answers[current] === true);
    el("no").classList.toggle("chosen", answers[current] === false);
    el("progress").textContent = `${Object.keys(answers).length} of ${total} judged` + (done ? "" : `, showing ${current + 1}`);
    if (done) return;
    const asked = current;
    const file = await (await fetch(`/pair/${asked}`)).blob();
    if (asked !== current) return;
    URL.revokeObjectURL(el("video").src);
    el("video").src = URL.createObjectURL(file);
  }

  el("video").addEventListener("playing", () => {
    ready = true;
    el("yes").disabled = el("no").disabled = false;
  });

  async function answer(same) {
    if (!ready) return;
    ready = false;
    const pair = current;
    try {
      const reply = await fetch("/answer", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pair, same }) });
      if (!reply.ok) throw new Error();
    } catch {
      el("progress").textContent = "That answer was not saved. Is the program still running?";
      ready = true;
      return;
    }
    answers[pair] = same;
    current += 1;
    show();
  }

  function back() {
    if (current === 0) return;
    current -= 1;
    show();
  }

  el("yes").onclick = () => answer(true);
  el("no").onclick = () => answer(false);
  el("back").onclick = back;
  document.addEventListener("keydown", event => {
    if (event.repeat || event.ctrlKey || event.metaKey || event.altKey) return;
    const key = event.key.toLowerCase();
    if (key === "y") answer(true);
    if (key === "n") answer(false);
  });

  fetch("/state").then(reply => reply.json()).then(state => {
    total = state.total;
    answers = state.answers;
    while (current in answers) current += 1;
    show();
  });
</script>
</html>
"""

# picks 5 random clips per game, skiping the left out ones
# clips used to choose settigns would make the score look better than it is
# the fixed seed gives the samepicks eveyr time
def pick_plays(pieces, left_out, rng, per_game=PLAYS_PER_GAME):
    by_clip = {}
    for i, piece in enumerate(pieces):
        by_clip.setdefault(piece["clip"], []).append(i)
    picked = []
    for game in sorted({clip.split("/")[0] for clip in by_clip}):
        usable = sorted(clip for clip in by_clip if clip.split("/")[0] == game and clip not in left_out)
        for clip in rng.choice(usable, per_game, replace=False):
            picked.append(int(rng.choice(by_clip[clip])))
    return picked


def piece_frames(piece):
    start, length = piece["start_frame"], piece["end_frame"] - piece["start_frame"]
    return [int(start + (n + 0.5) * length / FRAMES_PER_PIECE) for n in range(FRAMES_PER_PIECE)]


def features_file(folder, clip):
    return Path(folder) / Path(clip).with_suffix(".npz")


def load_siglip():
    import timm

    return timm.create_model(SIGLIP, pretrained=True, num_classes=0).eval()

# shrinks each frame and has SigLIP turn it into a list of numbers
# frames that look alike get similar numebrs so they can be compared
def image_features(model, images):
    import torch
    from PIL import Image

    small = [np.asarray(Image.fromarray(image[..., ::-1]).resize((224, 224), Image.Resampling.BICUBIC)) for image in images]
    batch = torch.from_numpy(np.stack(small)).permute(0, 3, 1, 2).float() / 127.5 - 1
    with torch.inference_mode():
        return model(batch).numpy()


def embed_library(pieces, clips, folder, limit=None):
    wanted = {}
    for piece in pieces:
        wanted.setdefault(piece["clip"], set()).update(piece_frames(piece))
    todo = [clip for clip in wanted if not features_file(folder, clip).exists()][:limit]
    print(f"{len(wanted)} clips, {len(todo)} to do", flush=True)
    if not todo:
        return
    model = load_siglip()
    started = time.perf_counter()
    for count, clip in enumerate(todo, start=1):
        frames = sorted(wanted[clip])
        images = read_frames(Path(clips) / clip, wanted[clip])
        features = image_features(model, [images[frame] for frame in frames])
        file = features_file(folder, clip)
        file.parent.mkdir(parents=True, exist_ok=True)
        spare = file.with_suffix(".tmp")
        with open(spare, "wb") as f:
            np.savez(f, frames=frames, features=features)
        spare.replace(file)
        if count % 25 == 0 or count == len(todo):
            print(f"{count} of {len(todo)}, {(time.perf_counter() - started) / count:.2f} s per clip", flush=True)


def unit(vectors):
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


def piece_features(pieces, folder):
    saved = {}
    rows = []
    for piece in pieces:
        clip = piece["clip"]
        if clip not in saved:
            with np.load(features_file(folder, clip)) as data:
                saved[clip] = dict(zip(data["frames"].tolist(), unit(data["features"])))
        rows.append(np.mean([saved[clip][frame] for frame in piece_frames(piece)], axis=0))
    return unit(np.stack(rows))

# lists the searched clip and its same footage copies
# finidng the same video again isnt a real match, blocking it for all three methods keeps the test fair
def footage_copies(library, piece):
    clip = piece["clip"]
    whole = [other for other in library["pieces"] if other["clip"] == clip]
    kept = [{found["clip"] for found in search(queries, library, top=None, exclude=clip)} for queries in (whole, [piece])]
    return {other["clip"] for other in library["pieces"]} - set.intersection(*kept)


def top_pieces(scores, pieces, blocked, top=TOP):
    chosen, seen = [], set(blocked)
    for i in np.argsort(scores, kind="stable"):
        if pieces[i]["clip"] not in seen:
            seen.add(pieces[i]["clip"])
            chosen.append(int(i))
        if len(chosen) == top:
            break
    return chosen

# scores every library piece with all three methods, then ranks them the same way
# only the scoring differs, a better result comes from the method and not from different rules
def search_all(library, features, chosen, rng):
    pieces = library["pieces"]
    plays = []
    for i in chosen:
        blocked = footage_copies(library, pieces[i])
        scores = {
            "Hoopzam": match.compare(library["grids"][i], library["grids"])[0],
            "SigLIP": -features @ features[i],
            "Random": rng.random(len(pieces)),
        }
        plays.append({"piece": i, "blocked": sorted(blocked), "results": {name: top_pieces(scores[name], pieces, blocked) for name in METHODS}})
    return plays

# merges pieces that two methods share and shuffles the order within each play
def make_pairs(plays, rng):
    pairs = []
    for play in plays:
        methods = {}
        for name, results in play["results"].items():
            for result in results:
                methods.setdefault(result, []).append(name)
        results = sorted(methods)
        pairs += [{"query": play["piece"], "result": results[k], "methods": methods[results[k]]} for k in rng.permutation(len(results))]
    return pairs


def describe(piece):
    start, end = seconds(piece)
    return {"clip": piece["clip"], "start": start, "end": end}


def save_results(root, folder):
    file = folder / "results.json"
    # stops if the results were already saved
    # without it I could judge, chnage a setting and try again until the score looked good
    if file.exists():
        raise SystemExit(f"{file} already exists. The results are fixed before judging, so they are never made twice.")
    library = load_library(root / "library.db")
    pieces = library["pieces"]
    checked = check_clips(root)
    tuning, _ = split_clips([piece["clip"] for piece in pieces], checked)
    features = piece_features(pieces, folder / "siglip")
    pick_rng, random_rng, order_rng = (np.random.default_rng([SEED, n]) for n in range(3))
    chosen = pick_plays(pieces, checked | set(tuning) | STEP_8_SEARCHES, pick_rng)
    plays = search_all(library, features, chosen, random_rng)
    pairs = make_pairs(plays, order_rng)
    saved = {
        "seed": SEED,
        "siglip": SIGLIP,
        "frames_per_piece": FRAMES_PER_PIECE,
        "missing_feet": match.MISSING_FEET,
        "plays": [{**describe(pieces[play["piece"]]), "blocked": play["blocked"], "results": {name: [describe(pieces[i]) for i in found] for name, found in play["results"].items()}} for play in plays],
        "pairs": [{"query": describe(pieces[pair["query"]]), "result": describe(pieces[pair["result"]]), "methods": pair["methods"]} for pair in pairs],
    }
    spare = file.with_suffix(".tmp")
    spare.write_text(json.dumps(saved, indent=1))
    spare.replace(file)
    print(f"saved {len(plays)} plays and {len(pairs)} pairs to judge")


def load_pairs(folder):
    file = folder / "results.json"
    if not file.exists():
        raise SystemExit("no results yet. Run: python -m hoopzam.checks.evaluate search")
    return json.loads(file.read_text())["pairs"]


def pair_file(folder, number):
    return folder / "pairs" / f"{number}.mp4"


def cut_pair(pair, clips, file):
    file.parent.mkdir(parents=True, exist_ok=True)
    spare = file.with_suffix(".tmp")
    command = ["ffmpeg", "-y", "-v", "error"]
    for side in (pair["query"], pair["result"]):
        command += ["-ss", f"{side['start']:.3f}", "-t", f"{side['end'] - side['start']:.3f}", "-i", str(Path(clips) / side["clip"])]
    shape = "setpts=PTS-STARTPTS,fps=30,scale=960:540,setsar=1"
    command += [
        "-filter_complex", f"[0:v]{shape}[a];[1:v]{shape}[b];[a][b]hstack[v]", "-map", "[v]", "-an", "-map_metadata", "-1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-f", "mp4", str(spare),
    ]
    subprocess.run(command, check=True)
    spare.replace(file)


def cut_pairs(pairs, clips, folder):
    todo = [(pair, pair_file(folder, number)) for number, pair in enumerate(pairs) if not pair_file(folder, number).exists()]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda job: cut_pair(job[0], clips, job[1]), todo))
    print(f"{len(pairs)} videos ready")

# runs the judging page on my laptop
def make_server(total, folder, port):
    answers_file = folder / "answers.json"
    answers = dict(load_answers(answers_file))
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def reply(self, body, kind="application/json", status=200):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.reply(PAGE.encode(), "text/html; charset=utf-8")
            elif self.path == "/state":
                self.reply(json.dumps({"total": total, "answers": answers}).encode())
            elif self.path in {f"/pair/{number}" for number in range(total)}:
                self.reply(pair_file(folder, int(self.path.rsplit("/", 1)[1])).read_bytes(), "video/mp4")
            else:
                self.reply(b"{}", status=404)

        def do_POST(self):
            try:
                given = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                pair, same = given["pair"], given["same"]
            except (ValueError, KeyError, TypeError):
                return self.reply(b"{}", status=400)
            if self.path != "/answer" or type(pair) is not int or pair not in range(total) or type(same) is not bool:
                return self.reply(b"{}", status=400)
            with lock:
                answers[str(pair)] = same
                save_answers(answers, answers_file)
            self.reply(b"{}")

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def judge(folder, port):
    total = len(load_pairs(folder))
    missing = sum(not pair_file(folder, number).exists() for number in range(total))
    if missing:
        raise SystemExit(f"{missing} videos are missing. Run: python -m hoopzam.checks.evaluate videos")
    server = make_server(total, folder, port)
    address = f"http://127.0.0.1:{port}"
    print(f"judging page: {address} (press Ctrl+C here to stop, your answers are saved)", flush=True)
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()

# counts the yes answers and the plays with at least one yes
def tally(pairs, answers):
    counts = {name: {"yes": 0, "results": 0, "hits": set(), "plays": set()} for name in METHODS}
    for number, pair in enumerate(pairs):
        play = pair["query"]["clip"]
        for name in pair["methods"]:
            counts[name]["results"] += 1
            counts[name]["plays"].add(play)
            if answers[str(number)]:
                counts[name]["yes"] += 1
                counts[name]["hits"].add(play)
    return {name: {**count, "hits": len(count["hits"]), "plays": len(count["plays"])} for name, count in counts.items()}


def make_table(counts):
    lines = ["| Method | Results judged the same action | Plays with at least one |", "|---|---|---|"]
    for name, count in counts.items():
        lines.append(f"| {name} | {count['yes']} of {count['results']} | {count['hits']} of {count['plays']} |")
    return "\n".join(lines)


def report(folder):
    pairs = load_pairs(folder)
    answers = dict(load_answers(folder / "answers.json"))
    left = sum(str(number) not in answers for number in range(len(pairs)))
    if left:
        raise SystemExit(f"{left} of {len(pairs)} pairs are not judged yet. Results stay hidden until every pair is judged.")
    print(make_table(tally(pairs, answers)))


def main():
    root = data_dir()
    folder = root / "evaluate"
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["embed", "search", "videos", "judge", "report"])
    parser.add_argument("--limit", type=int)
    parser.add_argument("--port", type=int, default=8009)
    args = parser.parse_args()

    if args.action == "embed":
        embed_library(load_library(root / "library.db")["pieces"], root / "clips", folder / "siglip", args.limit)
    elif args.action == "search":
        save_results(root, folder)
    elif args.action == "videos":
        cut_pairs(load_pairs(folder), root / "clips", folder)
    elif args.action == "judge":
        judge(folder, args.port)
    else:
        report(folder)


if __name__ == "__main__":
    main()
