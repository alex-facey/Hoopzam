# Step 6: Team colours

## What it does

Splits the players into two teams by jersey colour and leaves out the referees. Then it uses the teams to repair the paths: it cuts paths that mix two people, and joins broken pieces of the same player.

**The broken path count went up, from 57 of 255 to 102 of 276 on the 20 clips.** Step 5's count missed a worse problem: 40 paths looked whole but changed jersey partway through. Those are now cut. Counting only paths that are whole and were never cut, it went from 155 to 174.

## New concepts

- **Grouping by colour (k-means, k = 2):** nobody tells the app the jersey colours. It finds the two colours that most player pictures sit close to.
- **Majority vote:** each clear picture of a player votes for a team, and most votes win. One blurry picture can't change the team.
- **Changing colour costs something:** a path is only cut if the new colour lasts. One change costs as much as 4 wrong votes.
- **A wrong join is worse than a broken path:** a broken path has a hole you can see. A wrong join is a movement no player made.

## Files

- `hoopzam/pipeline/teams.py`, in order:
  1. Looks at the jersey and shorts of each player. Skips pictures where someone stands in front or the player is cut off by the edge.
  2. Finds the two jersey colours, and ignores pixels that look like the floor or neither jersey.
  3. Cuts a path where the jersey changes, or where the player would have had to move impossibly far.
  4. Joins two pieces only if they are the same team, at most 2 seconds apart and close enough in feet, and no other teammate fits nearly as well.
  5. Names the teams with BARD's colour file for that game. Other clips get colours without names.
- `hoopzam/pipeline/positions.py`: keeps each player's team.
- `hoopzam/pipeline/preview.py`: `--teams` draws rings and trails in team colours. Referees get a thin grey ring marked "ref".
- `hoopzam/checks/tracking_check.py`: `joins` reports before and after, runs the hide test, and saves a picture of every join.
- `tests/test_teams.py`, plus new tests in `test_preview.py` and `test_tracking_check.py`.

Docs: [k-means](https://docs.opencv.org/4.x/de/d4d/tutorial_py_kmeans_understanding.html), [Lab colours in OpenCV](https://docs.opencv.org/4.x/de/d25/imgproc_color_conversions.html).

## Which clips were used for what

- **Building (settings were picked here):** Detroit 12, 13, 25, 34, 49.
- **Confirm (unseen):** Detroit 348, 393, 198 and Washington 135, 335, 44. No setting changed after looking at any of them.
- **Scoring only:** the 20 clips and the 4 outside clips from step 5. No setting changed after seeing their results.

## Broken paths, before and after

| Clips | Broken before | Broken after | Paths that changed jersey | Impossible jumps cut | Joins made | Whole and never cut, before | Whole, after |
|---|---|---|---|---|---|---|---|
| Building (5) | 8 of 54 | 11 of 55 | 9 | 6 | 10 | 37 | 44 |
| Confirm (6) | 6 of 71 | 19 of 78 | 7 | 5 | 4 | 56 | 59 |
| **The 20 clips** | **57 of 255** | **102 of 276** | 40 | 11 | 30 | 155 | 174 |
| Outside (4) | 3 of 46 | 6 of 48 | 4 | 2 | 2 | 38 | 42 |

Court error is unchanged (0.47 ft). Players found on the 20 clips went from 98.5% to 97.7%, and from 98.8% to 97.5% on the outside clips, because uncertain bits of path are dropped. Both are still well over the 85% limit.

## How wrong joins were checked

**1. The hide test.** Hide every player at the same moment for 0.25 to 2 seconds, let the app join them again, and compare with the real answer. It's harder than real life, where most players stay visible.

| Clips | Right | Wrong | Left broken |
|---|---|---|---|
| Building | 1020 | 4 | 1070 |
| Confirm | 1986 | 11 | 1493 |
| The 20 clips | 5254 | 47 | 6200 |
| Outside | 655 | 6 | 678 |

Of the joins it made on the 20 clips, 0.9% were wrong. It leaves more than half of them broken, on purpose.

**2. Pictures of every real join.** The AI assistant looked at the player before and after each one (number, shoes, hair).

| Clips | Joins | Same player | Wrong |
|---|---|---|---|
| Building | 10 | 9 | 1 (clip 49, path 4) |
| Confirm | 4 | 4 | 0 |
| The 20 clips | 30 | 28 | 2 (clip 148, path 11 and clip 369, path 1) |
| Outside | 2 | 2 | 0 |

All three wrong ones join two teammates. The two on the 20 clips had gaps of 1.6 and 2 seconds. They were left in, because fixing them would mean tuning on the scoring clips.

**3. Pictures of the jersey cuts** on the 20 clips and the outside clips, also checked by the AI assistant. 38 of the 40 cut paths on the 20 clips really switch to another person. The wrong ones are clip 412, path 7 and clip 460, path 10. Outside, 3 of 4 are real. In clip 4, a player lying on the floor was read as the other team.

## What doesn't work well yet

- **102 broken paths is a lot, and matching needs whole paths.** Most breaks are in crowds under the basket, where the detector loses players or no one could say who is who. Step 7 cuts clips into 5-second plays, so it should prefer stretches with few breaks.
- **Swaps between teammates can't be seen**, because the jersey is the same. The real number of mixed paths is higher than 40. The hide test can't see them either: it trusts each path as it is.
- **Extra people:** someone by the bench can be counted as a player. On 7 of the 20 clips, one team has more than 5 players at least 10% of the time.
- **Close-ups after a camera cut** can get the wrong team. The court isn't read there, so they aren't used.
- **Colour names are BARD's.** Washington's light blue jersey is called "gray". Clips without a colour file get the nearest colour word, which can be off.
- **Only 2 games and 4 outside clips were tested.** Two teams in similar colours would be harder.

## How to test

```
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.pipeline.teams C:/hoopzam-data/clips/bkn-vs-det-0022400861/34.mp4
.venv\Scripts\python -m hoopzam.pipeline.preview C:/hoopzam-data/clips/bkn-vs-det-0022400861/34.mp4 --teams
.venv\Scripts\python -m hoopzam.checks.tracking_check joins
.venv\Scripts\python -m hoopzam.checks.tracking_check report --tracks teams
```

`joins` also takes `--set building`, `--set confirm` or `--set outside`. Its pictures are saved in `<data folder>/check/joins/`, not in the repo.
