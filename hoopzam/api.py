# gives the page the clip list, tracking, videos and picture
# a web page cant read the db or data folder by itself, this is the bridge
import argparse
import json
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from threading import Lock
from urllib.parse import unquote

import cv2
import numpy as np
from flask import Flask, abort, jsonify, request, send_from_directory

from hoopzam.checks.evaluate import load_pairs, tally
from hoopzam.checks.tracking_check import load_answers
from hoopzam.core.clips import data_dir
from hoopzam.core.db import connect
from hoopzam.core.search import cut_queries, load_library, part_frames, search, search_clip
from hoopzam.pipeline.court import load_court
from hoopzam.pipeline.positions import place_people
from hoopzam.pipeline.track import load_tracks
from hoopzam.pipeline.upload import LONGEST, Uploads

PAGE = Path(__file__).resolve().parent.parent / "web" / "dist"
OPENING = "bos-vs-was-0022401217/218"
PICTURE_SIZE = (640, 360)
SHOTS = {"2PT Shot": "two", "3PT Shot": "three", "Free Throw": "free throw"}
ACTIONS = {
    "3PT Shot": "Three-pointer", "2PT Shot": "Two-pointer", "Free Throw": "Free throw", "Rebound": "Rebound", "Turnover": "Turnover",
    "Steal": "Steal", "Block": "Block", "Foul": "Foul", "Violation": "Violation",
}
RESULTS_SHOWN = 5
PAIRS_LIT = 5
SEARCHES_KEPT = 32
UPLOAD = "upload/"
BIGGEST_UPLOAD = 500 * 1024 * 1024


def game_name(folder):
    home, _, away = folder.split("-")[:3]
    return f"{home.upper()} vs {away.upper()}"


def result_tag(labels):
    shots = [f"{'made' if label['result'] else 'missed'} {SHOTS[label['action']]}" for label in labels if label["action"] in SHOTS]
    names = shots or [label["action"].lower() for label in labels]
    return ", ".join(dict.fromkeys(names)).capitalize()


def clip_lengths(library, step=4, fps=60):
    lengths = {}
    for file in sorted(Path(library).glob("times_*.txt")):
        for line in file.read_text().splitlines():
            row = json.loads(line)
            lengths[row["clip"]] = round(row["frames"] * step / fps, 1)
    return lengths


def list_clips(db, lengths):
    labels, clips = {}, []
    for label in db.execute("SELECT clip_id, action, result FROM labels ORDER BY rowid"):
        labels.setdefault(label["clip_id"], []).append(label)
    for row in db.execute("SELECT id, path, game FROM clips"):
        clip = row["path"].removesuffix(".mp4")
        clips.append({
            "id": clip,
            "game": game_name(row["game"]),
            "number": int(clip.split("/")[1]),
            "result": result_tag(labels.get(row["id"], [])),
            "seconds": lengths.get(row["path"]),
        })
    return sorted(clips, key=lambda clip: (clip["game"], clip["number"]))


def list_events(db):
    events = {}
    query = "SELECT clips.path, labels.action, labels.result, teams.name AS team FROM labels JOIN clips ON clips.id = labels.clip_id LEFT JOIN teams ON teams.clip_id = labels.clip_id AND teams.colour = labels.color ORDER BY labels.rowid"
    for row in db.execute(query):
        shot = row["action"] in SHOTS and row["result"] is not None
        result = ("made" if row["result"] else "missed") if shot else None
        events.setdefault(row["path"].removesuffix(".mp4"), []).append({"action": row["action"], "result": result, "team": row["team"]})
    return events


def filter_choices(events):
    found = [event for clip in events.values() for event in clip]
    seen = {event["action"] for event in found}
    return {
        "actions": [{"value": value, "name": name, "shot": value in SHOTS} for value, name in ACTIONS.items() if value in seen],
        "teams": sorted({event["team"] for event in found if event["team"]}),
    }

# checks if a clip passes the filters you chose
# one clip can have a missed tjree and thena  made two,call the filters have to fit the same event or that clip would be wrong
def fits(events, wanted):
    return not wanted or any(all(event[key] == value for key, value in wanted.items()) for event in events)


def match_for_page(found):
    closest = sorted(found["pairs"], key=lambda pair: pair[2])[:PAIRS_LIT]
    return {
        "clip": found["clip"].removesuffix(".mp4"),
        "score": round(found["score"], 2),
        "mirrored": found["flipped"],
        "yourStart": found["query_start"],
        "start": found["start"],
        "length": min(found["query_end"] - found["query_start"], found["end"] - found["start"]),
        "pairs": [[yours, theirs, round(feet, 1)] for yours, theirs, feet in closest],
    }


def accuracy_rows(folder):
    if not (folder / "results.json").exists() or not (folder / "answers.json").exists():
        return None
    pairs, answers = load_pairs(folder), dict(load_answers(folder / "answers.json"))
    if any(str(number) not in answers for number in range(len(pairs))):
        return None
    return [{"method": method, **count} for method, count in tally(pairs, answers).items()]

# reverses the court mapping so feet on the court becomes pixels
# step 4 went from pixels to feet therefor trailes are stored in feet and drawing them needs the opposite flow
def floor_views(courts):
    views = {}
    for frame, matrix in courts.items():
        if matrix is None:
            continue
        back = np.linalg.inv(np.asarray(matrix, dtype=float))
        views[frame] = [float(f"{value:.7g}") for value in (back / np.abs(back).max()).ravel()]
    return views

# shrinks the saved tracking to what the page draws and leaves out referees
# the ring goes at the bottom middle of each box, because thats where the feet touch the floor
def tracking_for_page(tracks, courts):
    players = [path for path in tracks["people"] if path["label"] == "player"]
    spots = {path["id"]: {spot["frame"]: [spot["x"], spot["y"]] for spot in path["spots"]} for path in place_people({**tracks, "people": players}, courts)}
    people = []
    for path in players:
        points = []
        for point in path["points"]:
            x1, _, x2, y2 = point["box"]
            on_floor = spots.get(path["id"], {}).get(point["frame"], [None, None])
            points.append([point["frame"], round((x1 + x2) / 2, 1), round(y2, 1), round(x2 - x1, 1), *on_floor])
        people.append({"id": path["id"], "team": path.get("team"), "points": points})
    ball = []
    for point in tracks["ball"]:
        x1, y1, x2, y2 = point["box"]
        ball.append([point["frame"], round((x1 + x2) / 2, 1), round((y1 + y2) / 2, 1), round(x2 - x1, 1), int(point["filled"])])
    return {"fps": tracks["fps"], "step": tracks["step"], "teams": tracks.get("teams", []), "people": people, "ball": ball, "views": floor_views(courts)}


def save_picture(video, out_file):
    capture = cv2.VideoCapture(str(video))
    capture.set(cv2.CAP_PROP_POS_FRAMES, int(capture.get(cv2.CAP_PROP_FRAME_COUNT) / 2))
    found, image = capture.read()
    capture.release()
    if not found:
        return False
    out_file.parent.mkdir(parents=True, exist_ok=True)
    small = cv2.resize(image, PICTURE_SIZE, interpolation=cv2.INTER_AREA)
    out_file.write_bytes(cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes())
    return True


def create_app(root, page=PAGE):
    root, page = Path(root).resolve(), Path(page).resolve()
    if not (root / "library.db").exists():
        raise SystemExit(f"no database at {root / 'library.db'}. Build it with: python -m hoopzam.core.db")
    with closing(connect(root / "library.db")) as db:
        clips = list_clips(db, clip_lengths(root / "library"))
        events = list_events(db)
    choices = filter_choices(events)
    library = load_library(root / "library.db")
    searchable = {piece["clip"].removesuffix(".mp4") for piece in library["pieces"]}
    one_search = Lock()
    uploads = Uploads(root / "uploads")
    known = {clip["id"] for clip in clips}
    app = Flask(__name__, static_folder=None)

    # refuses any clip that isnt in the library(already finsihed uplaod are allowed too)
    # without it someone could type a made up address and try to open other files on computer
    def check(clip):
        upload = uploads.known.get(clip.removeprefix(UPLOAD)) if clip.startswith(UPLOAD) else None
        if clip not in known and (upload is None or upload["state"] != "done"):
            abort(404)

    def place(clip):
        check(clip)
        if clip.startswith(UPLOAD):
            folder = root / "uploads" / clip.removeprefix(UPLOAD)
            return {"video": folder / "clip.mp4", "tracks": folder / "teams.json", "court": folder / "court.json", "picture": folder / "picture.jpg", "positions": folder / "positions.json"}
        return {
            "video": root / "clips" / f"{clip}.mp4", "tracks": root / "library" / "teams" / f"{clip}.json",
            "court": root / "library" / "court" / f"{clip}.json", "picture": root / "pictures" / f"{clip}.jpg",
        }

    def wanted_part():
        start, end = (request.args.get(name, type=float) for name in ("from", "to"))
        if start is None and end is None:
            return None
        if start is None or end is None or not 0 <= start < end <= LONGEST:
            abort(400)
        return start, end

    # ranks the library for one clip and remmebrs the last 32 searches
    # a search takes about 2 seconds, keeping the full ranking makes changin a filter instant, and lets filters reach every play, not only the five on screen
    @lru_cache(maxsize=SEARCHES_KEPT)
    def ranking(clip, part=None):
        if not clip.startswith(UPLOAD):
            return search_clip(library, f"{clip}.mp4", top=None)
        positions = json.loads(place(clip)["positions"].read_text())
        return search(cut_queries(positions, clip, part and part_frames(positions, *part)), library, top=None)

    @app.get("/api/clips.json")
    def all_clips():
        opening = OPENING if OPENING in known else next(iter(known), None)
        return jsonify({"opening": opening, "clips": clips, "filters": choices, "searchable": len(searchable)})

    @app.get("/api/matches/<path:clip>.json")
    def matches(clip):
        check(clip)
        wanted = {key: request.args[key] for key in ("action", "result", "team") if request.args.get(key)}
        with one_search:
            ranked = ranking(clip, wanted_part())
        fitting = [found for found in ranked if fits(events.get(found["clip"].removesuffix(".mp4"), []), wanted)]
        return jsonify({"readable": bool(ranked) if clip.startswith(UPLOAD) else clip in searchable, "fitting": len(fitting), "matches": [match_for_page(found) for found in fitting[:RESULTS_SHOWN]]})

    @app.post("/api/uploads")
    def add_upload():
        name = request.headers.get("X-File-Name")
        if not name or not request.content_length:
            abort(400)
        if request.content_length > BIGGEST_UPLOAD:
            abort(413)
        return jsonify({"id": uploads.add(unquote(name), iter(lambda: request.stream.read(1 << 20), b""))}), 202

    @app.get("/api/uploads/<number>.json")
    def upload_progress(number):
        if number not in uploads.known:
            abort(404)
        return jsonify(uploads.known[number])

    @app.get("/api/accuracy.json")
    def accuracy():
        rows = accuracy_rows(root / "evaluate")
        if rows is None:
            abort(404)
        return jsonify(rows)

    @app.get("/api/tracking/<path:clip>.json")
    def tracking(clip):
        files = place(clip)
        tracks_file, court_file = files["tracks"], files["court"]
        if not tracks_file.exists() or not court_file.exists():
            abort(404)
        return jsonify(tracking_for_page(load_tracks(tracks_file), load_court(court_file)[1]))

    @app.get("/api/videos/<path:clip>.mp4")
    def video(clip):
        file = place(clip)["video"]
        return send_from_directory(file.parent, file.name, conditional=True)

    @app.get("/api/pictures/<path:clip>.jpg")
    def picture(clip):
        files = place(clip)
        file = files["picture"]
        if not file.exists() and not save_picture(files["video"], file):
            abort(404)
        return send_from_directory(file.parent, file.name, max_age=86400)

    @app.get("/")
    @app.get("/<path:file>")
    def web_page(file="index.html"):
        if not (page / "index.html").exists():
            return "The page isn't built yet. In the web folder, run: npm install, then npm run build", 503
        return send_from_directory(page, file)

    return app


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5050)
    args = parser.parse_args()
    print("Loading the play library...", flush=True)
    app = create_app(data_dir())
    print(f"Hoopzam is running at http://127.0.0.1:{args.port}")
    app.run("127.0.0.1", args.port, threaded=True)


if __name__ == "__main__":
    main()
