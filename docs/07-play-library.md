# Step 7: Play library

## What it does

Runs the whole pipeline on every clip of three games on Kaggle, cuts the results into 5-second plays that all face the same basket, and saves them in a database.

| | |
|---|---|
| Clips run on Kaggle | 585 of 585, 0 failed |
| Plays saved | 723 |
| Plays turned around to face the same basket | 367 |
| Clips that gave no play | 23 (17 had under 5 seconds of readable court, 6 had paths too incomplete) |

Step 8 changed how plays are cut and turned: see [Step 8](08-find-similar-plays.md). The numbers above are from before that change.

## New concepts

- **Resuming:** every finished clip is saved right away and skipped next time, so a stopped run loses almost nothing.
- **5-second window:** plays are only comparable if they are the same length. Each clip gives as many windows as fit without overlapping.
- **Completeness:** how much of the 5 seconds each player was really seen. A window scores higher when its paths are whole, so one whole path counts more than two halves.
- **Same basket:** a play at the right end is turned 180 degrees. Turning keeps left and right as the players see them. Flipping them is Step 8's job.
- **SQLite:** a database in one file, with no server. [Python sqlite3 docs](https://docs.python.org/3/library/sqlite3.html).

## Files

- `hoopzam/pipeline/run_library.py`: downloads the clips, splits them between the two GPUs, runs every stage on each one, records failures, restarts a crashed worker and packs `results.zip`.
- `notebooks/07_run_library.ipynb`: the Kaggle cells that call it.
- `hoopzam/core/cut.py`: picks the 5-second windows inside one camera shot and turns them to one basket. A window needs a completeness of at least 0.5.
- `hoopzam/core/db.py`: builds `library.db` from the results, and loads plays back.
- `tests/test_run_library.py`, `tests/test_cut.py`, `tests/test_db.py`.

The database has `clips`, `labels`, `teams`, `plays` and `paths`. Positions are in feet on the court. Labels belong to the whole clip, because BARD doesn't say when in the clip each action happens.

## What doesn't work well yet

- **The basket is chosen from where players are in the last second.** 55 of the 723 plays start on one half and end on the other, so part of each shows the other direction. A play that ends just as everyone runs back may still be turned by the half they are leaving.
- **The direction was only spot-checked.** The AI assistant looked at 12 random plays and all 12 matched the basket on screen.
- **Labels can fall outside the play.** A clip longer than 5 seconds keeps all its labels on every play cut from it.
- **Paths are still broken in places.** Step 8 has to handle players who are missing for part of a play.

## How to test

```
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.core.db
.venv\Scripts\python -m hoopzam.core.db --show bkn-vs-det-0022400861/34.mp4
```

The second command builds `<data folder>/library.db` from `<data folder>/library/`, which is the unzipped `results.zip` from Kaggle.
