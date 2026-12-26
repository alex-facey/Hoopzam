# Step 3: Follow players

## What it does

Step 2 finds boxes in each frame but doesn't know who is who. `track.py` links the boxes over time, so each person becomes one path with one ID, and builds one path for the ball. `preview.py` draws the paths on the clip.

## New concepts

- **Tracking by detection:** detect every frame first, then link the boxes between frames.
- **ByteTrack:** guesses where each person will be next and gives their ID to the box that overlaps the guess the most. It uses sure boxes first, then less sure ones, which are often half-hidden players.
- **Joining broken paths:** if one path stops and another starts within 1.5 seconds, close to where the first was heading, they are treated as the same person.
- **Filling gaps:** short gaps get a straight line between the two known spots. These points are marked `filled`, so later steps know they're a guess.
- **Shot:** a stretch of video with no camera cut. Paths never cross a cut.

## Files

- `hoopzam/pipeline/track.py`, in order:
  1. Removes copies. The detector often returns the same box twice, for example as player and referee.
  2. Splits the clip at camera cuts. It checks if the boxes still line up, not how the picture looks, because camera flashes turn the floor white for a frame and look like cuts.
  3. Links people with ByteTrack. Each path's label (player or referee) is a majority vote.
  4. Joins broken paths, drops very short ones and fills gaps.
  5. Picks the ball path: the chain of ball boxes with the highest total confidence where no jump is impossibly fast.
- `hoopzam/pipeline/preview.py`: draws a ring, an ID and a 1-second trail per person, and a circle on the ball (thin when that spot was filled in). Referees are grey. Colours are per ID for now; team colours come in Step 6.
- `tests/test_track.py`, `tests/test_preview.py`: made-up boxes and tiny black videos.

ByteTrack comes from Roboflow's [`trackers`](https://github.com/roboflow/trackers) package (Apache 2.0), because it was [removed from `supervision`](https://supervision.roboflow.com/latest/how_to/track_objects/). Like `rfdetr`, it's installed by hand and isn't in `requirements.txt`, so the one test that needs it is skipped on GitHub.

## Results on the 5 clips

These are counts, not accuracy. Step 5 measures accuracy.

| Clip | Player paths | Referee paths | Frames with a ball (including filled) |
|---|---|---|---|
| 12 | 11 | 4 | 100 of 109 |
| 13 | 10 | 3 | 109 of 125 |
| 25 | 10 | 4 | 128 of 128 |
| 34 | 12 | 4 | 101 of 107 |
| 49 | 13 | 3 | 75 of 76 |

More than 10 player paths means someone left the picture and came back, or a path broke and wasn't joined. Clip 34 also has a cut to a close-up, which starts new paths.

## What doesn't work well yet

- **Swapped IDs:** when players pile up, two can trade IDs. In clip 12, IDs 10 and 14 swap under the basket. Only position is used, not jersey colour.
- **Bent trails:** trails are in pixels, so they bend when the camera pans. Step 4 can fix this by using spots on the court.
- **Jumping rings:** when a player's legs are hidden, the box gets shorter and the ring jumps up.
- The first frame of each shot has no rings, because ByteTrack only gives an ID from the second sighting.

## How to test

```
.venv\Scripts\python -m pip install trackers
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.pipeline.track C:/hoopzam-data/boxes/bkn-vs-det-0022400861/25.json
.venv\Scripts\python -m hoopzam.pipeline.preview C:/hoopzam-data/clips/bkn-vs-det-0022400861/25.mp4
```

The preview is saved as `<data folder>/previews/bkn-vs-det-0022400861/25.mp4`.
