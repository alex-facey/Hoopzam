# Step 9: Accuracy score

## What it does

Measures how often a result really shows the same action. Hoopzam is compared with a basic AI video search (SigLIP) and with random picks, on 15 plays with 3 results each.

## Results

| Method | Results judged the same action | Plays with at least one |
|---|---|---|
| Hoopzam | 19 of 45 | 11 of 15 |
| SigLIP | 11 of 45 | 6 of 15 |
| Random | 5 of 45 | 5 of 15 |

- **Hoopzam did best on both counts,** but more than half of its results (26 of 45) were judged a different action, and 4 of the 15 plays got no match at all.
- **SigLIP only returned clips from the same game,** all 45 times. It matches how the picture looks, like the arena and the jerseys. 30 of Hoopzam's 45 results came from another game, and 13 of those were a Yes.

15 plays is a small test, so small differences between methods don't mean much.

## How the test works

- **The 15 plays:** 5 per game, picked at random with a fixed seed. The 100 tuning clips, the Step 5 check clips and the three Step 8 test searches were left out.
- **One piece per play:** each search uses one random 5-second piece, and all three methods search with that same piece.
- **Same rules for all three:** same library, top 3, each clip shown once. The searched clip and its same-footage copies are blocked for every method.
- **Fixed before judging:** all results were saved first, and the code refuses to make them again.
- **Judging:** I judged every pair myself, by eye, without knowing which method picked each clip. The only question was "Same action?".
- **Shared results:** if two methods return the same piece, it is judged once and counts for both.

## New concepts

- **Baseline:** a simpler method to compare with. A score means little without one.
- **Image features:** [SigLIP](https://huggingface.co/timm/vit_base_patch16_siglip_224.webli) turns a picture into a list of numbers, and similar pictures get similar numbers. It sees how a frame looks, not how players move.
- **Blind judging:** hiding the method, so I can't favour my own project.

SigLIP reads 5 frames per piece, one from the middle of each second, and the 5 lists are averaged. Frames are squeezed to 224 x 224 so the sides of the court are not cut off.

## Files

- `hoopzam/checks/evaluate.py`: picks the plays, runs the three methods, cuts the videos, runs the judging page and makes the table.
- `tests/test_evaluate.py`

## Limits of this test

- **One judge, no written rule.** Someone else could answer differently.
- **Not perfectly blind.** The method is never shown, but arenas and jerseys are visible, so I could have guessed. SigLIP's results were always from the same arena.
- **Some repeated footage can remain.** Step 8's copy check can miss clips that share only part of the 5 seconds.

## How to test

SigLIP needs one package that is not in `requirements.txt`, because only this check uses it:

```
.venv\Scripts\python -m pip install timm
```

```
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.checks.evaluate embed
.venv\Scripts\python -m hoopzam.checks.evaluate search
.venv\Scripts\python -m hoopzam.checks.evaluate videos
.venv\Scripts\python -m hoopzam.checks.evaluate judge
.venv\Scripts\python -m hoopzam.checks.evaluate report
```

`embed` downloads the 372 MB model once and can stop and resume. `search` only works once, and `report` refuses to run until every pair is judged.
