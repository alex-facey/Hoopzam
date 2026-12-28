# Step 4: Map the court

## What it does

Step 3 gives each player a path in pixels, but pixels mean something different every time the camera moves. This step works out where the court is in each frame, then turns every player's feet into a spot on a real 94 x 50 ft NBA court.

## New concepts

- **Keypoint model:** instead of drawing boxes, it finds 33 known court points (corners, free throw line, three-point line) and gives each one a confidence score.
- **Homography:** a 3x3 grid of numbers (a matrix) that turns a pixel into a spot on a flat floor. It only works for things on the floor, which is why we use feet.
- **RANSAC:** tries many small groups of points, keeps the fit most points agree with, and ignores the wrong ones.
- **Smoothing:** each frame is read alone, so the court shakes a little. Following each court point along a smooth curve through the nearby frames removes most of the shake.

## Files

- `hoopzam/pipeline/train_detector.py` and `notebooks/04_train_court.ipynb`: train the court point model on Kaggle.
- `hoopzam/pipeline/court.py`, in order:
  1. Lists where the 33 points are on a real court, in feet.
  2. Finds the points in each frame with the trained model.
  3. Fits the court with the confident points. It gives up if there are fewer than 5, or if they are all on one line.
  4. Smooths the fits inside each shot, never across a camera cut.
  5. Saves the points and the matrix per frame. The matrix is empty when the court can't be read.
- `hoopzam/pipeline/positions.py`: turns each player's feet into feet on the court. It skips unreadable frames and anyone more than 6 ft outside the lines.
- `hoopzam/pipeline/preview.py`: `--lines` draws the court lines (green) and the confident points (red) on the clip. This is only for checking, not a feature of the page.
- `tests/test_court.py`, `tests/test_positions.py`, `tests/test_preview.py`: a made-up camera and made-up boxes.

Docs: [RF-DETR](https://rfdetr.roboflow.com/), [OpenCV homography](https://docs.opencv.org/4.x/d9/dab/tutorial_homography.html).

## Training result, and why not to trust it

The full run took 5h 17m on Kaggle. From `test_scores.json`:

| Score | Value |
|---|---|
| keypoint mAP 50 | 1.000 |
| keypoint mAP 50-95 | 0.986 |

**These scores are too good, because the test pictures are not really new.** The image set has several frames from each short clip, and they were split at random. The Roboflow page shows 50 of the 850 pictures without an account. All 50 are from one game, and all 7 test pictures among them come from a clip that is also in the training pictures. The other 800 were not checked.

So the score shows the model can read clips it has already seen. It doesn't show how it does on a new arena. The real clips below are a fairer check, and Step 5 is the real test.

## Results on 5 real clips

These clips are from a game (Brooklyn at Detroit) that isn't in the 50 pictures I could see. **Left-out error:** hide one point, fit the court with the others, and see how far off the hidden point lands. It checks that the points agree with each other. It is not the true court error, which Step 5 measures with spots clicked by hand.

| Clip | Basket | Frames read | Left-out error, typical | Left-out error, worst 10% above |
|---|---|---|---|---|
| 12 | right | 109 of 109 | 0.44 ft | 1.34 ft |
| 13 | both, full fast break | 125 of 125 | 0.45 ft | 1.19 ft |
| 25 | left | 128 of 128 | 0.36 ft | 0.90 ft |
| 34 | right | 80 of 107 | 0.46 ft | 1.04 ft |
| 49 | left | 76 of 76 | 0.36 ft | 0.86 ft |

The 27 unread frames in clip 34 are a close-up after a camera cut, so skipping them is right.

These clips were used to fix the two problems below, so they can't be among Step 5's 20 clips.

## What was off, and the fix

- **Lagging lines:** smoothing assumed the camera moves at a constant speed, so the lines slid off when a pan sped up or slowed down. It now follows a curve. On clip 49 the gap between the lines and the points went from 0.52 ft to 0.27 ft.
- **The point under the basket:** nothing is painted there, so the people who labelled the pictures had to guess. The model puts it about 0.8 ft too close to the baseline at both ends. Points 6 and 26 are now left out of the fit.

## What doesn't work well yet

- **Around half court:** fewer points are in view there (often 5 to 7, none of them on the near half of the floor), and the picture is blurry on a fast break. In clip 13 the lines and points disagree by about 1 ft there, compared with 0.2 to 0.4 ft near a basket. In one blurry frame I measured, the model put the middle of the half-court line about 1.4 ft from the painted line. Smoothing brings it closer but doesn't fix it. Players close to the near sideline are probably worse, because the fit has to guess that side.
- **Points never seen:** points 5, 17, 20 and 32 never showed up with enough confidence, and point 14 did in only one frame, because the near sideline is usually hidden by the score bar or the crowd. Their positions are untested.
- **Impossible speeds:** 0.2% to 2.4% of the movements in each clip are faster than 30 ft/s, which no player runs. The causes are from Step 3: hidden legs move the feet, and swapped IDs jump between players. A jumping player also looks further away than they are.
- **One arena:** all 5 clips are from the same game.

## How to test

```
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.pipeline.court C:/hoopzam-data/clips/bkn-vs-det-0022400861/25.mp4
.venv\Scripts\python -m hoopzam.pipeline.positions C:/hoopzam-data/tracks/bkn-vs-det-0022400861/25.json
.venv\Scripts\python -m hoopzam.pipeline.preview C:/hoopzam-data/clips/bkn-vs-det-0022400861/25.mp4 --lines
```

Without a GPU, `court.py` takes 5 to 15 minutes per clip. The video is saved as `<data folder>/previews/bkn-vs-det-0022400861/25_court.mp4`.
