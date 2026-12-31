# Step 11: Find more like this

## What it does

"Find more like this" on the player page searches the whole clip and shows the five closest plays. The chosen one plays beside your clip, and the five closest player pairs share a colour in both.

| | |
|---|---|
| Starting the app | about 3.5 s, to load the library once |
| One search | about 2 s typical (1.0 to 3.7 s over 16 clips) |
| Changing a filter | instant, the search isn't run again |

## New concepts

- **Search once, filter after:** a search ranks every play, not only the five on screen. Filters go through that full ranking, so they reach the whole library. The last 32 searches are kept in memory.
- **Filtering on one event:** a clip can hold a missed three and then a made two. All the chosen filters have to fit the same event, so that clip is not a "made three". The team is the team of the player who did it.
- **Two videos, one clock:** the first clip is the clock. The second is sped up or slowed by 5% if it slips, and jumps back if it slips a lot. After a skip, a drag or the end of the 5 seconds, both wait until both are ready ([seeked event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLMediaElement/seeked_event)).

The matching itself did not change in this step. Search results now also carry the distance between each pair of players, which was already worked out while pairing them.

## Uploading your own clip

"Upload a clip" on the opening page cleans the clip up, tracks it and opens it in the player. From there it is searched like any library play. Uploads are kept in `<data folder>/uploads`, never in the repo or the library.

What happens to a clip:

1. **Clean up:** black borders are cropped, the picture is resized to 720p, and paused stretches and camera changes are cut out. The parts that are left are tried from the longest down.
2. **Read the court:** 5 spread-out frames first. If most of them can't be read, the next part is tried. If no part works, the page says so and stops there.
3. **Find the players,** then follow them and split the teams, with the same code as the library.

The page says why when a clip is under 5 seconds, over 30 seconds, not a video, or the court can't be read. The whole clip is searched by default. On clips longer than 5.2 seconds, two handles pick a part of it.

New concepts:

- **Finding camera changes:** the colours of the third of a second before and after each moment are compared. A new camera changes them a lot and for good. A flash is over too quickly to count, and a moving camera changes them slowly.
- **One model at a time:** the court model and the player model run in two separate programs, one after the other. When a program ends, Windows gets all its memory back. A second upload waits for the first.
- **Fewer court frames:** the court model is the slowest part, so it reads every 3rd tracked frame. The smoothing from Step 4 fills in the frames between, and now looks 8 frames each way (5 before).

### Is the fast court still accurate?

The setting was picked on 100 library clips that aren't in the Step 5 check, then scored once on the 20 clips with the saved clicks. The limit was 0.1 ft worse.

| Court error | Slow (every frame) | Fast (every 3rd) |
|---|---|---|
| Typical | 0.47 ft | 0.53 ft |
| Worst 10% above | 1.37 ft | 1.54 ft |
| Half-court pictures | 0.69 ft | 1.03 ft |
| All other pictures | 0.44 ft | 0.45 ft |
| Players found | 98.5% | 98.5% |
| Readable clips | 20 of 20 | 20 of 20 |

It passes. Almost all of the loss is at half court, where the camera moves fastest. The library itself still uses every frame.

### How long it takes

On my laptop, without a GPU, one run each:

| Clip | Part used | Slow | Fast |
|---|---|---|---|
| Outside clip 1, 16 s with borders and a pause | 10.1 s | 8 min 14 s | 4 min 43 s |
| Outside clip 2, borders | 5.4 s | 4 min 42 s | 2 min 33 s |
| Outside clip 3, borders | 5.2 s | 5 min 47 s | 2 min 28 s |
| Library clip BKN vs DET 25 | 8.5 s | 6 min 47 s | 3 min 56 s |

Times move around with what else the laptop is doing. The library clip took 3 min 33 s to 4 min 13 s in later runs.

### Checked on real clips

- **A library clip finds itself first:** 0.1 ft apart, and the next best play is 7.1 ft.
- **Outside clips 1, 2 and 3** worked as raw recordings. Clip 4 is 4.4 seconds, so it is refused as too short.
- **Camera changes:** 12 of 80 library clips were cut. The AI assistant looked at all 12 and each one was a real change.
- **An unreadable court** was only tested with a made-up test pattern, not a real close-up.

## Files

- `hoopzam/api.py`: loads the library at the start, and gives the page matches, filter choices and the accuracy numbers.
- `hoopzam/core/match.py`, `search.py`: pairs now include their distance in feet.
- `web/src/Results.jsx`: the results page, with searching, filters and the ranked plays.
- `web/src/SideBySide.jsx`: the two clips, their colours and the shared play bar.
- `web/src/pairedVideos.js`: keeps the two videos together. It acts like one video, so the play bar from Step 10 works on it.
- `web/src/Accuracy.jsx`: the Step 9 numbers, counted from the saved answers by the code in `checks/evaluate.py`.
- `hoopzam/pipeline/upload.py`: cleans up an upload, runs the pipeline on it and keeps the list of uploads.
- `hoopzam/pipeline/court.py`: picks which frames to read.
- `hoopzam/core/cut.py`, `search.py`: can cut only a chosen part, and turn a new clip into searches.
- `hoopzam/checks/tracking_check.py`: `speeds` compares the settings, `--fast` scores the fast court.
- `web/src/Upload.jsx`: the progress page.
- `web/src/PartPicker.jsx`, `partRange.js`: picking a part of the clip.
- `tests/test_upload.py`, `test_api.py`, and the `.test.js` files in `web/src`

## Good to know

- **"Feet apart on average" is the Step 8 score.** Moments where a player can't be compared count as 18 ft, so it isn't a pure distance.
- **The closest play is not always a real match.** In Step 9, 26 of 45 results were judged a different action. The accuracy page says so.
- **23 of the 585 clips can't be searched,** because too few players were followed for 5 seconds. The page says so.
- **A mirrored match is only labelled.** The video itself is not flipped.
- **A lit player can lose their ring for a moment** where the tracking lost them.

## What doesn't work well yet

- **Half court is less accurate on uploads** (see the table above).
- **Uploads are still slow.** Most of the time left is finding the players on every tracked frame.
- **A cut between two wide shots in the same arena can be missed,** because the colours are nearly the same. The tracking usually still splits there, so a search doesn't mix the two shots.
- **Teams in uploads only have a colour,** because there is no label to say which team it is.
- **There is no list of old uploads on the page.** The page address of an upload keeps working.
- **ffmpeg has to be installed.**

## How to test

```
.venv\Scripts\python -m pytest
cd web
npm test
npm run build
cd ..
.venv\Scripts\python -m hoopzam.checks.tracking_check speeds
.venv\Scripts\python -m hoopzam.checks.tracking_check report --fast
.venv\Scripts\python -m hoopzam.api
```

Then open http://127.0.0.1:5050.
