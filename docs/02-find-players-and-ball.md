# Step 2: Find players and the ball

## What it does

Trains an RF-DETR detector on Kaggle's free GPU, using 654 labelled basketball images from Roboflow. Then `detect.py` runs the trained model on a clip, saves a list of boxes for every frame, and can draw the boxes onto a video so I can check them by eye.

## New concepts

- **Object detector:** a model that looks at one image and returns a box, a label and a confidence score for each thing it finds.
- **Fine-tuning:** RF-DETR already knows shapes and edges from everyday photos. We train it a bit more on basketball images instead of starting from nothing.
- **Epoch:** one pass through all the training images.
- **Train / valid / test split:** it learns from train, valid picks the best version during training, and test is only used once at the end so the score is honest.
- **mAP:** the usual detector score from 0 to 1. mAP 50 counts a box as right if it overlaps the real box by at least half. mAP 50-95 is stricter and averages over tighter overlaps.
- **Checkpoint:** the trained model saved as a file. It lives in the data folder, never in git.
- **Threshold:** the lowest confidence a box needs to be kept.
- **Kaggle Secrets:** where the Roboflow key lives, so it never appears in the notebook or the repo.

## Labels

The image set has 10 classes. `detect.py` simplifies them:

- `player`, `player-in-possession`, `player-jump-shot`, `player-layup-dunk`, `player-shot-block` → `player`
- `ball`, `ball-in-basket` → `ball`
- `referee`, `rim`, `number` stay as they are

## Files

- `hoopzam/pipeline/train_detector.py`: downloads version 18 of the image set from Roboflow, fine-tunes RF-DETR Medium, scores it on the test images and saves the scores to `test_scores.json` next to the model.
- `hoopzam/pipeline/detect.py`: loads the model, reads a clip with OpenCV, runs the model on every Nth frame (15 per second by default), keeps boxes above the threshold, simplifies the labels, and saves JSON with the clip's fps and, for each processed frame, its frame number, time and boxes. With `--draw` it writes a 15 fps video with the boxes on it.
- `notebooks/02_train_detector.ipynb`: gets the code from GitHub, installs packages, reads the key from Kaggle Secrets, then runs a 1-epoch test and the full training.
- `tests/test_detect.py`: tests the label rules, the box rows, saving and loading, skipping frames with the right frame numbers and times, and the drawn video, using a fake model and tiny black videos.
- `requirements.txt`: adds `opencv-python-headless`. `rfdetr` and `roboflow` are installed in the notebook (and in my venv by hand), not in this file, so GitHub's test run doesn't have to download PyTorch.

## Results

- 1-epoch test run on a Kaggle T4: 1 min 57 s in total, test mAP 50 = 0.275, mAP 50-95 = 0.174. This was only to check that everything runs.
- Full run (up to 50 epochs, early stopping on) on a Kaggle T4: 44 minutes. Scores on the test images it never saw, from `test_scores.json`:

| Score | Value |
|---|---|
| mAP 50 | 0.867 |
| mAP 50-95 | 0.611 |
| mAP 75 | 0.706 |
| Precision | 0.867 |
| Recall | 0.816 |
| F1 | 0.838 |

These are averages over all 10 classes. The file has no score for each class on its own, so it doesn't show how well the small ball is found compared with players.

### On 5 real clips

Clips 49 (steal), 12 (3-pointer), 13 (2-pointer), 25 (block) and 34 (foul), at 15 frames per second, threshold 0.4. These are counts, not accuracy: nobody has marked where the players really are in these frames. That's Step 5's job.

| Clip | Frames | Players per frame (median, min to max) | Exactly 10 players | Referees (median) | Ball found | Frames with 2+ balls |
|---|---|---|---|---|---|---|
| 49 | 76 | 10 (8 to 12) | 43% | 2 | 89% | 10 |
| 12 | 109 | 9 (6 to 12) | 34% | 2 | 74% | 1 |
| 13 | 125 | 7 (5 to 10) | 2% | 2 | 76% | 3 |
| 25 | 128 | 10 (7 to 12) | 52% | 3 | 83% | 2 |
| 34 | 107 | 9 (1 to 11) | 35% | 2 | 78% | 4 |

From looking at frames by eye:

- In wide shots, players and referees are found well, and so is the ball in the air during a shot.
- Fewer than 10 players is mostly because they are off-screen (the camera follows one half of the court) or because of a close-up. Clip 34's 1-player frame is a face close-up.
- Players bunched together sometimes get one box for two people, or an extra box.
- The ball is often missed when a player is holding it or it's hidden behind bodies.
- There are some false balls in the crowd, one at 0.83 confidence. Step 3's ball path will need to ignore balls that jump somewhere impossible.

Speed on my laptop (no GPU): about 1.1 s per processed frame, so 84 to 154 s for these 5 to 8 second clips.

### Frames per second

The clips are 60 fps. `detect.py --fps 15` (the default) runs the model on every 4th frame and saves each one's real frame number and time, so the boxes still line up with the video. This can be raised in Step 3 if tracking loses players.

## How to test

```
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.pipeline.detect C:/hoopzam-data/clips/bkn-vs-det-0022400861/49.mp4 --draw
```

The second command needs the trained model in `<data folder>/models/detector/`. It saves `<data folder>/boxes/bkn-vs-det-0022400861/49.json` and `49.mp4` with the boxes drawn on.
