# Step 11: Find more like this

This covers part 1: searching from the page, side by side, filters and accuracy. Uploading a clip is part 2 and isn't built yet.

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

The matching itself did not change. Search results now also carry the distance between each pair of players, which was already worked out while pairing them.

## Files

- `hoopzam/api.py`: loads the library at the start, and gives the page matches, filter choices and the accuracy numbers.
- `hoopzam/core/match.py`, `search.py`: pairs now include their distance in feet.
- `web/src/Results.jsx`: the results page, with searching, filters and the ranked plays.
- `web/src/SideBySide.jsx`: the two clips, their colours and the shared play bar.
- `web/src/pairedVideos.js`: keeps the two videos together. It acts like one video, so the play bar from Step 10 works on it.
- `web/src/Accuracy.jsx`: the Step 9 numbers, counted from the saved answers by the code in `checks/evaluate.py`.
- `tests/test_api.py`, `web/src/pairedVideos.test.js`, `web/src/tracking.test.js`

## Good to know

- **"Feet apart on average" is the Step 8 score.** Moments where a player can't be compared count as 18 ft, so it isn't a pure distance.
- **The closest play is not always a real match.** In Step 9, 26 of 45 results were judged a different action. The accuracy page says so.
- **23 of the 585 clips can't be searched,** because too few players were followed for 5 seconds. The page says so.
- **A mirrored match is only labelled.** The video itself is not flipped.
- **A lit player can lose their ring for a moment** where the tracking lost them.

## How to test

```
.venv\Scripts\python -m pytest
cd web
npm test
npm run build
cd ..
.venv\Scripts\python -m hoopzam.api
```

Then open http://127.0.0.1:5050.
