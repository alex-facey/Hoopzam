# Step 10: The page with tracking on video

## What it does

Opens a page with "Upload a clip" in the centre and the play library below it. Picking a play opens a player that draws rings, trails and the ball on the video. Each one has its own on/off button.

Uploading starts working in Step 11, and the page says so.

## How to run it

First time only (needs [Node.js](https://nodejs.org)):

```
.venv\Scripts\python -m pip install -r requirements.txt
cd web
npm install
npm run build
cd ..
```

Every time:

```
.venv\Scripts\python -m hoopzam.api
```

Then open http://127.0.0.1:5050. Press Ctrl+C in the terminal to stop it. After changing anything in `web/src`, run `npm run build` in `web` again.

## New concepts

- **API:** the page asks Python for data at set addresses, like `/api/clips.json`. [Flask docs](https://flask.palletsprojects.com/).
- **Component:** a piece of the page in its own file, such as the player. [React docs](https://react.dev/learn).
- **Canvas on top of the video:** a clear sheet over the video that is wiped and redrawn for every frame. The video itself never changes.
- **Frame callback:** the browser says exactly which frame it is showing ([requestVideoFrameCallback](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback)). The normal video clock can be a little off, which would put rings next to the players.
- **Filling in between:** the tracking has every 4th frame. Positions in between are worked out from the frames on either side.
- **Trails pinned to the floor:** the camera pans, so old screen positions slide away from where the player really ran. Each trail is stored in feet on the court and turned back into pixels for the frame on screen. The court map itself is never shown.

## Files

- `hoopzam/api.py`: gives the page the clip list, tracking, videos and pictures. It only reads saved results.
- `web/src/data.js`: the only file that loads data.
- `web/src/tracking.js`: works out where everything goes and draws it.
- `web/src/TrackedVideo.jsx`: a video with the drawing on top, redrawn for each frame.
- `web/src/Player.jsx`, `Controls.jsx`: the player page, its on/off buttons and the play bar.
- `web/src/Opening.jsx`, `Library.jsx`, `App.jsx`: the opening page, the library and moving between them.
- `web/src/style.css`: the look.
- `tests/test_api.py`, `web/src/tracking.test.js`

Clip titles are the game and a play number. The number is the clip's file name in BARD. The result (made two, foul) is only a small tag.

## Do the rings line up?

Checked on two clips by comparing the browser's picture with the raw video frames and the saved boxes:

- **Paused, after skipping, after dragging the bar and at a smaller size:** the rings matched the frame on screen.
- **While playing:** at most one frame behind (1/60 of a second) at the 8 moments checked.

Full screen was checked with the same layout, but not with the real button.

## What doesn't work well yet

- **The tracking's own mistakes show.** A wrong or missing box in the saved tracking is a wrong or missing ring. The page doesn't fix it.
- **No trails where the court wasn't read.** In a sample of 50 clips, about 4% of frames had no court reading.
- **Some players have no clear team.** They get a pink ring, and the player page says "Team unclear".
- **A dashed ball ring is a filled-in position.** The ball wasn't seen in that frame.
- **The page tests don't run on GitHub yet.** GitHub only runs pytest, so run `npm test` yourself.

## How to test

```
.venv\Scripts\python -m pytest
cd web
npm test
```
