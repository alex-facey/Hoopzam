# Step 8: Find similar plays

## What it does

Takes a clip from the library and ranks the other clips by how closely the players moved the same way. For each result it says which seconds matched in both clips, who was paired with who, and whether the match is mirrored.

| | |
|---|---|
| Pieces in the library | 3056, from 562 clips |
| One search on the laptop | 2.3 s typical (1.0 to 3.1 s over 20 clips), plus about 5 s to load the library once |

## New concepts

- **Play as a grid:** each 5-second piece becomes the spot of up to 10 players at 25 moments, with gaps where a player was not seen.
- **Pairing:** the [Hungarian algorithm](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html) finds the one-to-one player pairing with the smallest total distance.
- **Missing cost:** a moment that cannot be compared counts as 18 ft, and no distance counts as more than that. A play with few comparable players cannot look close.
- **Overlapping pieces:** a new piece starts every second, so the same movement can line up when it starts at a different time.
- **Mirrored:** each search is also tried flipped left to right.
- **Self-test:** blur a stored piece, search with it and see where its own clip ranks.

The score is in feet: the average over players and moments, including the missing cost. Lower is closer.

## Files

- `hoopzam/core/match.py`: turns a piece into a grid, pairs the players and scores two plays.
- `hoopzam/core/search.py`: ranks the library, shows each clip once and runs the self-test.
- `hoopzam/core/cut.py`: now cuts overlapping pieces and picks the basket from the whole possession.
- `hoopzam/core/db.py`: can load every piece at once.
- `hoopzam/pipeline/preview.py`: `--match` makes the side-by-side video.
- `tests/test_match.py`, `tests/test_search.py`, `tests/test_cut.py`.

## Which basket

Step 7 turned a play by where players were in the last second. Now a moment counts only when at least 4 players are seen and the middle one is more than 15 ft from half court. Moments in between count toward the end the players are heading to. Each piece takes the end it mostly shows.

42 of 564 camera shots face both ways, because play changes ends inside them. The AI assistant checked 12 random pieces and two of those changes against the video, and all matched.

## Same footage under another name

Some BARD clips show the same seconds of the game in different files, so Step 1's duplicate check could not see it. Left in, a play would "match itself".

Search drops a clip from the same game that scores under 4.5 ft without mirroring. The AI assistant compared game clocks to set this: pairs up to 4.4 ft were the same footage, and pairs from 4.6 ft were different plays. The 20 clips from Step 5 were left out of that measurement.

## Self-test

This only shows that a play can find itself. **It is not match accuracy.** That is Step 9.

200 clips that were not used to pick settings, out of 562. The blur moves each player by about that many feet, hides up to 40% of each path and removes one player.

| Blur | Own clip is top 1 | Own clip is in top 5 |
|---|---|---|
| 2 ft | 99.5% | 100% |
| 4 ft | 99.5% | 100% |
| 6 ft | 99.0% | 100% |
| Random picks | 0.2% | 0.9% |

The missing cost was picked on 100 other clips. The test is easy: the stored piece is exactly as long and starts at the same moment as the search.

## What doesn't work well yet

- **The same-footage cut-off has a thin margin.** Clips that share only part of 5 seconds can still appear as results.
- **The best real matches are not very close.** The top results in the three test videos scored 4.6 to 7.9 ft per player.
- **Teams are ignored when pairing**, so an attacker can be paired with a defender.
- **The ball is not compared.**
- **Court errors are still in the library.** Some camera angles from behind the basket are read wrongly.

## How to test

```
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.core.db
.venv\Scripts\python -m hoopzam.core.search bos-vs-was-0022401217/218.mp4
.venv\Scripts\python -m hoopzam.pipeline.preview bos-vs-was-0022401217/218.mp4 --match
.venv\Scripts\python -m hoopzam.core.search --self-test
```

The database has to be rebuilt once (second command). The self-test takes about 10 minutes.
