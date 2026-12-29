# Step 5: Tracking check

## What it does

This is the go or no-go. It checks the tracking against answers I gave by hand on 20 clips that were never used while building. Then it does the same on 4 clips from outside the dataset, scored separately.

**Decision: go.** All three limits passed on the 20 clips.

## New concepts

- **Ground truth:** my clicks and counts are the correct answers, and the app is marked against them.
- **Court error:** I click a known court spot. The app turns that pixel into feet, and the error is how far it lands from where the spot really is.
- **Typical (median):** the middle error when they are sorted, so a few bad ones don't hide the usual result. The "worst 10%" number shows those bad ones.
- **Unseen clips:** clips used to fix the app make it look better than it is, so they can't be used to score it.

## Files

- `hoopzam/checks/tracking_check.py`
  - `click`: shows each picture, a small court with a red dot, and saves every answer.
  - `report`: compares the answers with the tracking and checks the limits.
- `tests/test_tracking_check.py`: made-up courts, paths and answers.
- `<data folder>/check/`: the lists of pictures and my answers, one pair for the 20 clips (`main`) and one for the outside clips (`outside`). Not in the repo.

## How the clips were picked

- 10 clips from Brooklyn at Detroit: 411, 180, 246, 460, 436, 358, 28 (random) and 7, 92, 148 (fast breaks).
- 10 clips from Boston at Washington: 353, 129, 412, 195, 442, 387, 369 (random) and 22, 100, 141 (fast breaks).
- Pictures at 30% and 70% of each clip, plus a half-court picture for 4 of the fast breaks. 44 pictures in total.
- "Readable" was decided before seeing results: the court is read in at least 90% of the frames of some 5-second stretch.

## Results

| Limit | Needed | Result | Passed |
|---|---|---|---|
| Typical court error | 2 ft or less | 0.47 ft | yes |
| Visible players found | at least 85% | 98.5% of 390 | yes |
| Readable clips | at least 14 of 20 | 20 of 20 | yes |

| Court error | Typical | Worst 10% above | Clicks |
|---|---|---|---|
| All | 0.47 ft | 1.37 ft | 162 |
| Detroit | 0.34 ft | 1.25 ft | 77 |
| Washington | 0.64 ft | 1.35 ft | 85 |
| Half-court pictures | 0.69 ft | 2.04 ft | 29 |
| All other pictures | 0.44 ft | 1.13 ft | 133 |
| Fast-break clips | 0.64 ft | 1.84 ft | 59 |

## Outside clips

4 screen recordings of YouTube highlights from other games and TV feeds: Minnesota at Golden State, Philadelphia at the Clippers, Portland at Detroit, and Oklahoma City at Houston. These scores don't count towards the go or no-go.

I scored cleaned-up copies, not the raw recordings: black borders cropped, resized to 720p, and the paused player and fades to other cameras cut off. 9 pictures in total.

| | Outside clips | The 20 clips |
|---|---|---|
| Typical court error | 0.35 ft (34 clicks) | 0.47 ft |
| Worst 10% above | 0.76 ft | 1.37 ft |
| Visible players found | 98.8% of 80, plus 3 extra | 98.5% of 390, plus 10 extra |
| Readable clips | 3 of 4 | 20 of 20 |
| Broken paths | 3 of 46 | 57 of 255 |

- The fourth clip isn't a failure. It's 4.4 seconds long and "readable" needs 5 seconds, so it's too short to judge. Its court was read in every frame.
- **Biggest miss, 5.05 ft (clip 1):** a real mistake by the app. The camera was moving fast at half court and the app put the half-court line in the wrong place.
- **Second biggest, 2.97 ft (clip 1):** a wrong click. I clicked where the three-point line meets the baseline and not the corner. The app had the corner right. It stays in the score, because answers aren't changed after seeing results.
- 4 short clips is a small test. It shows the tracking can work on other games and feeds, not that it always will. The lower numbers don't mean it's better on outside clips.

## What doesn't work well yet

- **Broken paths (to fix in step 6):** 57 of 255 player paths start or stop in the middle of a play. In clip 100 it's 10 of 20. There was no limit for this, but matching needs whole paths.
- **Half court is still the weak spot:** about 1.6 times the error of the other pictures on the 20 clips, and the biggest miss on the outside clips.
- **The worst misses on the 20 clips are real:** the biggest is 4.5 ft (clip 7), then 3.7 ft (clip 141) and 3.2 ft (clip 442). All three are on the side closest to the camera.
- **Extra players:** the app counted 10 more players than I did across the 44 pictures.

## What this doesn't check

- Only the number of players is compared, so a wrong person could hide a missed player.
- It doesn't count players who swap IDs.
- Raw screen recordings with black borders, a paused player or camera cuts. The outside clips were cleaned up first.

## How to test

```
.venv\Scripts\python -m pytest tests/test_tracking_check.py
.venv\Scripts\python -m hoopzam.checks.tracking_check report
.venv\Scripts\python -m hoopzam.checks.tracking_check report --set outside
```
