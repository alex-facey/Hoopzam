# Turns BARD's labels into a clean list of plays
# Every later step starts from this list, free throws have no running play to match and duplicae videos would let a play find itself as a match
import argparse
import ast
import csv
import hashlib
import os
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# find the data folder from .env or uses data/
# *my project is in my onedrive and I dont want the 3gb of videos in there*
def data_dir():
    load_dotenv()
    return Path(os.getenv("HOOPZAM_DATA", "data"))


@dataclass
class Play:
    path: str
    game: str
    actions: list


def read_labels(labels_file, game):
    plays = []
    with open(labels_file, encoding="utf-8", newline="") as f:
        # delimiter splits each row on semicolons
        # the actions column is full of commas so splittingo n commas would cut it into pieces
        for row in csv.DictReader(f, delimiter=";"): 
            path = row["urls"]
            if path.split("/")[0] != game:
                continue
            # turns the actions text into a real python list
            # the text is written in python syntax so a JSON reader fails on it(literal_eval only reads plain values and never runs code so its safe)
            actions = ast.literal_eval(row["actions"])
            plays.append(Play(path=path, game=game, actions=actions))
    return plays

# marks a play as a free throw if it holds only free throws and rebounds
# those clips have no movement worth matching
# and one is kept because it has a shot in it
def is_free_throw(play):
    names = {action["action"] for action in play.actions}
    return "Free Throw" in names and names <= {"Free Throw", "Rebound"}


def file_hash(file):
    digest = hashlib.sha256()
    # feeds the file to SHA-256
    # reading in chunks keeps memory low  even for bigger videos
    with open(file, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_plays(plays, clips_dir):
    clips_dir = Path(clips_dir)
    seen = set()
    kept = []
    dropped = Counter()
    for play in plays:
        # drops free throws before looking at the file
        # checking the label is instant but hashing reads the whole video
        if is_free_throw(play):
            dropped["free throw"] += 1
            continue
        file = clips_dir / play.path
        if not file.exists():
            dropped["missing file"] += 1
            continue
        fingerprint = file_hash(file)
        if fingerprint in seen:
            dropped["duplicate"] += 1
            continue
        # keeps the first video with each fingerprint and drops any later copy
        # BARD's duplicates have different file names but identical bytes so compring only names would miss them 
        # comparing the same fingerprints is what catches them
        seen.add(fingerprint)
        kept.append(play)
    return kept, dropped


def load_plays(labels_file, clips_dir, game):
    return clean_plays(read_labels(labels_file, game), clips_dir)


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", default=root / "labels" / "dataset_paths.csv")
    parser.add_argument("--clips", default=root / "clips")
    parser.add_argument("--game", default="bkn-vs-det-0022400861")
    args = parser.parse_args()

    labelled = read_labels(args.labels, args.game)
    kept, dropped = clean_plays(labelled, args.clips)
    print(f"{args.game}: {len(labelled)} labelled, {len(kept)} kept")
    for reason, count in dropped.items():
        print(f"  dropped {count} ({reason})")


if __name__ == "__main__":
    main()
