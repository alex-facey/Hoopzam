# saves the plays, labels, and paths
# loads them back
# later steps can read one file instead of opening a bunch of small ones
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from hoopzam.core.clips import data_dir
from hoopzam.core.cut import cut_clip

SCHEMA = """
CREATE TABLE clips (id INTEGER PRIMARY KEY, path TEXT UNIQUE, game TEXT, fps REAL, step INTEGER);
CREATE TABLE labels (clip_id INTEGER REFERENCES clips, player TEXT, action TEXT, result INTEGER, assisted INTEGER, other_player TEXT, color TEXT);
CREATE TABLE teams (clip_id INTEGER REFERENCES clips, number INTEGER, name TEXT, colour TEXT);
CREATE TABLE plays (id INTEGER PRIMARY KEY, clip_id INTEGER REFERENCES clips, start_frame INTEGER, end_frame INTEGER, shot INTEGER, rotated INTEGER, completeness REAL);
CREATE TABLE paths (play_id INTEGER REFERENCES plays, path_id INTEGER, team INTEGER, coverage REAL, spots TEXT);
CREATE INDEX paths_of_play ON paths (play_id);
"""
LABEL_FIELDS = ("player", "action", "result", "assisted", "other_player", "color")


def connect(db_file):
    db = sqlite3.connect(db_file)
    db.row_factory = sqlite3.Row
    return db


def create(db_file):
    db = connect(db_file)
    db.executescript(SCHEMA)
    return db


def save_clip(db, clip, positions, plays):
    clip_id = db.execute("INSERT INTO clips (path, game, fps, step) VALUES (?, ?, ?, ?)", (clip["path"], clip["game"], positions["fps"], positions["step"])).lastrowid
    for action in clip["actions"]:
        db.execute("INSERT INTO labels VALUES (?, ?, ?, ?, ?, ?, ?)", (clip_id, *(action.get(field) for field in LABEL_FIELDS)))
    for number, team in enumerate(positions["teams"], start=1):
        db.execute("INSERT INTO teams VALUES (?, ?, ?, ?)", (clip_id, number, team["name"], team["colour"]))
    for play in plays:
        row = (clip_id, play["start"], play["end"], play["shot"], play["rotated"], play["completeness"])
        play_id = db.execute("INSERT INTO plays (clip_id, start_frame, end_frame, shot, rotated, completeness) VALUES (?, ?, ?, ?, ?, ?)", row).lastrowid
        for path in play["paths"]:
            spots = json.dumps([[spot["frame"], spot["x"], spot["y"], int(spot["filled"])] for spot in path["spots"]])
            db.execute("INSERT INTO paths VALUES (?, ?, ?, ?, ?)", (play_id, path["id"], path["team"], path["coverage"], spots))


def play_ids(db, clip=None):
    query = "SELECT plays.id FROM plays JOIN clips ON clips.id = plays.clip_id"
    if clip:
        return [row["id"] for row in db.execute(query + " WHERE clips.path = ? ORDER BY plays.id", (clip,))]
    return [row["id"] for row in db.execute(query + " ORDER BY plays.id")]


def load_play(db, play_id):
    row = db.execute("SELECT plays.*, clips.path, clips.game, clips.fps, clips.step FROM plays JOIN clips ON clips.id = plays.clip_id WHERE plays.id = ?", (play_id,)).fetchone()
    if row is None:
        return None
    play = dict(row)
    play["rotated"] = bool(play["rotated"])
    play["labels"] = [dict(label) for label in db.execute(f"SELECT {', '.join(LABEL_FIELDS)} FROM labels WHERE clip_id = ?", (play["clip_id"],))]
    play["teams"] = [dict(team) for team in db.execute("SELECT number, name, colour FROM teams WHERE clip_id = ? ORDER BY number", (play["clip_id"],))]
    play["paths"] = [
        {"id": path["path_id"], "team": path["team"], "coverage": path["coverage"], "spots": json.loads(path["spots"])}
        for path in db.execute("SELECT * FROM paths WHERE play_id = ? ORDER BY coverage DESC", (play_id,))
    ]
    return play


def load_pieces(db):
    query = "SELECT plays.id, plays.start_frame, plays.end_frame, clips.path AS clip, clips.fps, clips.step FROM plays JOIN clips ON clips.id = plays.clip_id ORDER BY plays.id"
    pieces = {row["id"]: {**dict(row), "paths": []} for row in db.execute(query)}
    for path in db.execute("SELECT * FROM paths ORDER BY play_id, coverage DESC, path_id"):
        pieces[path["play_id"]]["paths"].append({"id": path["path_id"], "team": path["team"], "coverage": path["coverage"], "spots": json.loads(path["spots"])})
    return list(pieces.values())


def build(library, db_file):
    library, db_file = Path(library), Path(db_file)
    clips = json.loads((library / "plays.json").read_text())
    spare = db_file.with_suffix(".tmp")
    spare.unlink(missing_ok=True)
    counts = {"clips": 0, "missing": 0, "without plays": 0, "plays": 0, "rotated": 0}
    with closing(create(spare)) as db:
        for clip in clips:
            file = library / "positions" / Path(clip["path"]).with_suffix(".json")
            if not file.exists():
                counts["missing"] += 1
                continue
            positions = json.loads(file.read_text())
            plays = cut_clip(positions)
            save_clip(db, clip, positions, plays)
            counts["clips"] += 1
            counts["without plays"] += not plays
            counts["plays"] += len(plays)
            counts["rotated"] += sum(play["rotated"] for play in plays)
        db.commit()
    spare.replace(db_file)
    return counts


def show(db_file, clip):
    with closing(connect(db_file)) as db:
        ids = play_ids(db, clip)
        if not ids:
            print(f"no plays for {clip}")
        for play_id in ids:
            play = load_play(db, play_id)
            start, end = play["start_frame"] / play["fps"], play["end_frame"] / play["fps"]
            turned = "turned around" if play["rotated"] else "not turned"
            print(f"play {play_id}: {start:.1f}s to {end:.1f}s, {turned}, completeness {play['completeness']:.2f}")
            print(f"  labels: {', '.join(label['action'] for label in play['labels'])}")
            names = {team["number"]: team["name"] or team["colour"] for team in play["teams"]}
            for path in play["paths"]:
                print(f"  path {path['id']} ({names.get(path['team'], 'no team')}): {path['coverage']:.0%} complete")


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", default=root / "library")
    parser.add_argument("--db", default=root / "library.db")
    parser.add_argument("--show")
    args = parser.parse_args()

    if args.show:
        show(args.db, args.show)
        return
    counts = build(args.library, args.db)
    print(", ".join(f"{count} {name}" for name, count in counts.items()))
    print(f"saved {args.db}")


if __name__ == "__main__":
    main()
