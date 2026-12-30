# turns each playrs path into spots on the court
# uses the feet because they touch the floor and the matric only works on the floor
# skisp unreadable frames, no spot is better thne wrong one
import argparse
import json
from pathlib import Path

from hoopzam.core.clips import data_dir
from hoopzam.pipeline.court import LENGTH, WIDTH, convert, load_court
from hoopzam.pipeline.track import feet, load_tracks


def on_court(x, y, margin=6):
    return -margin <= x <= LENGTH + margin and -margin <= y <= WIDTH + margin


def place_people(tracks, courts):
    placed = []
    for path in tracks["people"]:
        spots = []
        for point in path["points"]:
            matrix = courts.get(point["frame"])
            if matrix is None:
                continue
            x, y = convert(matrix, [feet(point["box"])])[0]
            if on_court(x, y):
                spots.append({"frame": point["frame"], "x": round(float(x), 2), "y": round(float(y), 2), "filled": point["filled"]})
        if spots:
            placed.append({"id": path["id"], "label": path["label"], "team": path.get("team"), "shot": path["shot"], "spots": spots})
    return placed


def main():
    root = data_dir()
    parser = argparse.ArgumentParser()
    parser.add_argument("tracks")
    parser.add_argument("--court", default=root / "court")
    parser.add_argument("--out", default=root / "positions")
    args = parser.parse_args()

    tracks_file = Path(args.tracks)
    name = Path(tracks_file.parent.name) / tracks_file.name
    tracks = load_tracks(tracks_file)
    _, courts = load_court(Path(args.court) / name)
    people = place_people(tracks, courts)
    out_file = Path(args.out) / name
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps({"fps": tracks["fps"], "step": tracks["step"], "teams": tracks.get("teams", []), "people": people}))
    print(f"{tracks_file.name}: placed {len(people)} of {len(tracks['people'])} people, saved {out_file}")


if __name__ == "__main__":
    main()
