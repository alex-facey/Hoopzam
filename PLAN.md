## MVP

Pick an NBA clip and press "Find more like this". Hoopzam finds other plays where the players moved the same way and shows the best match side by side with the clip I picked. Both clips have tracking on screen: a ring on every player in their team's colour, a trail showing where they just ran, and the ball. Every layer has its own on/off button. In a match, the players who moved the same way light up in the same colour in both clips. I can filter results (made threes only, one team). An accuracy page shows how often Hoopzam finds a real match, compared with a basic AI video search and with random picks. I can also upload my own NBA clip (one play, about 5 to 15 seconds, with most of the court visible) and find plays like it. Hoopzam is for 5-on-5 NBA plays and runs on my own computer. There is no hosted version. Everything is free: no paid services.

Pitch: **Shazam for basketball plays.**

## How it works

1. Find every player and the ball in each frame.
2. Follow each player from frame to frame, so each one becomes a path.
3. Work out where the court is in the picture, so every path is measured in feet on the court and not in pixels. This is what makes two clips from different arenas and camera angles comparable. It runs behind the scenes.
4. Save every play's paths.
5. To find matches, compare the paths of one play with the paths of every other play and rank them by how close they are.

Steps 1 to 4 are heavy, so they run once on Kaggle's free GPU and the results are saved. Step 5 is light and runs on my computer.

## Stack

- Python, PyTorch and OpenCV (video and AI)
- RF-DETR (finds players, the ball and court points; Apache 2.0 licence)
- trackers with ByteTrack (follows players between frames)
- NumPy and SciPy (compares paths)
- SQLite (plays, labels and paths)
- Flask (the API)
- React with Vite (the page), with a canvas on top of the video for the tracking lines
- pytest and GitHub Actions (tests run on every push)
- Kaggle Notebooks (free GPU)

Not using Ultralytics YOLO: its AGPL licence would apply to the whole project.

## Data

| What | Where | Used for |
|---|---|---|
| NBA clips (BARD) | https://huggingface.co/datasets/GabrieleGiudici/BARD | The plays. 2024-25 season, one folder per game, about 3 GB each |
| Labels for the clips | https://github.com/GabrieleGiudic/BARD (`dataset/` and `colors/`) | Filters: action, made or missed, jersey number, jersey colour |
| Player and ball images | https://universe.roboflow.com/roboflow-jvuqo/basketball-player-detection-3-ycjdo | Training the detector (654 images, CC BY 4.0) |
| Court point images | https://universe.roboflow.com/roboflow-jvuqo/basketball-court-detection-2 | Training the court model (850 images, CC BY 4.0) |

Accounts needed, all free: Kaggle (phone verified, to turn on the GPU and internet) and Roboflow (to download the two image sets).

Start with one game: `bkn-vs-det-0022400861`. Add two more in step 7. Don't download the whole set, it's 182 GB.

Clips, labels and model files go in a data folder. By default that's `data/` in the project. To keep them somewhere else (for example outside a OneDrive folder), put `HOOPZAM_DATA=<any folder>` in `.env`. I use `HOOPZAM_DATA=C:/hoopzam-data`.

Get one game (change `data/` to your folder if you set `HOOPZAM_DATA`):

```
pip install huggingface_hub
python -c "from huggingface_hub import snapshot_download; snapshot_download('GabrieleGiudici/BARD', repo_type='dataset', allow_patterns='bkn-vs-det-0022400861/*', local_dir='data/clips')"
```

Things to know:
- Some events share the same video file, so duplicates have to be removed or a play will match itself.
- The label files use `;` between columns, not commas.
- There are no labels for play type (pick and roll, off-ball screen) or team name. Team comes from the jersey colour and the game.
- **Never commit NBA clips.** The dataset has an open licence, but the NBA's terms don't allow showing its footage publicly without permission. `data/`, `models/` and `.env` stay in `.gitignore`, and a data folder set by `HOOPZAM_DATA` is outside the repo anyway. NBA clips, videos and raw frames never go in the repo. The one exception for pictures is app screenshots in the README, which can show NBA players. The demo video in step 12 goes on YouTube, and the README only links to it.

## Steps

12 steps. Steps can have substeps, listed as a checklist under the step.

- [x] Step 1: Setup and clips (repo, tools, one game of clips on my computer, and a clean list of plays with duplicates and free throws removed)
  - [x] venv, requirements.txt, folders, .gitignore
  - [x] GitHub Actions runs pytest on every push
  - [x] Download one game and the label files
  - [x] `clips.py` reads the labels and removes duplicates and free throws
  - [x] Tests, doc
- [x] Step 2: Find players and the ball (train the detector on Kaggle and draw boxes on a few clips)
  - [x] Kaggle notebook set up with the GPU on
  - [x] Train RF-DETR on the player and ball images
  - [x] `detect.py` runs it on a clip and saves the boxes
  - [x] Score it on images it never saw
  - [x] Tests, doc
- [x] Step 3: Follow players (each player keeps the same ID through the clip; first preview video with rings and trails)
  - [x] `track.py` links boxes into paths with ByteTrack
  - [x] Join paths that break when players cross
  - [x] Ball path, with short gaps filled in
  - [x] `preview.py` makes a video with rings and trails
  - [x] Tests, doc
- [x] Step 4: Map the court (turn pixels into feet on the court, even while the camera moves)
  - [x] Train the court point model on Kaggle
  - [x] `court.py` matches court points to a real NBA court
  - [x] Smooth it between frames and skip frames where the court can't be read (close-ups, replays)
  - [x] `positions.py` turns each player's feet into a spot on the court
  - [x] Tests, doc
- [x] Step 5: Tracking check on 20 clips (the go or no-go: is the tracking accurate enough for matching to work?)
  - [x] Pick 20 clips that weren't used while building
  - [x] Small tool where I click known court spots and count the players I can see
  - [x] `tracking_check.py` reports court error in feet, players found and broken paths
  - [x] Test on NBA clips from outside BARD (other games, other camera feeds) and report the results separately
  - [x] Decide: go, fix, or switch to the backup plan
  - [x] Tests, doc
- [x] Step 6: Team colours (split players into two teams and leave out the referees)
  - [x] `teams.py` groups players by jersey
  - [x] One team per player for the whole clip, by majority vote
  - [x] Join broken paths using team colour and position (57 of 255 player paths broke mid-play in step 5). Pick the settings on clips that aren't in the 20 or the outside ones, then report broken paths before and after
  - [x] Link jersey colour to team name for each game
  - [x] Team colours in the preview video
  - [x] Tests, doc
- [x] Step 7: Build the play library (run everything on three games and save it in a database)
  - [x] Download two more games
  - [x] `run_library.py` runs every clip on Kaggle and can pick up where it stopped
  - [x] Cut each clip into 5-second plays, all facing the same basket
  - [x] `db.py` saves plays, labels and paths in SQLite
  - [x] Tests, doc
- [x] Step 8: Find similar plays (the matching engine)
  - [x] `match.py` scores how close two plays are
  - [x] Pair up players between the two plays, so I know who matches who
  - [x] Handle a player whose path is missing for part of a play
  - [x] Mirrored plays count as a match: compare each play the normal way and flipped left to right, keep the better score and save whether it was flipped (with a test)
  - [x] Clips longer than 5 seconds are compared using overlapping 5-second pieces across their whole length, both the library clips and the clip being searched
  - [x] `search.py` ranks the library by the best matching piece, shows each library clip only once, and returns which seconds matched in both clips
  - [x] Self-test: blur a play's paths and check it can still find itself
  - [x] Tests, doc
- [x] Step 9: Accuracy score (how often are the matches real?)
  - [x] Baseline: a basic AI video search (SigLIP image features)
  - [x] Blind judging page: my clip and a result, "same action?" yes or no, without showing which method found it
  - [x] I judge 15 plays, top 3 results each, for all three methods (135 clips to judge)
  - [x] `evaluate.py` makes the results table
  - [x] Tests, doc
- [x] Step 10: The page with tracking on video (design, then a clip player with on/off buttons for every layer)
  - [x] Install the design skills and describe the look from `inspo/`
  - [x] HTML mockup I approve first
  - [x] The page opens with "Upload a clip" front and centre. Browsing the library comes second (the upload itself starts working in step 11)
  - [x] Flask API for clips and tracking
  - [x] React page with the clip library and player
  - [x] Rings, trails and ball drawn on the video, each with an on/off button
  - [x] Tests, doc
- [x] Step 11: Find more like this (the main feature on the page)
  - [x] "Find more like this" button and ranked results
  - [x] Side-by-side view, both clips playing their matching parts together
  - [x] Matching players light up in the same colour in both clips
  - [x] "Mirrored" label on results that matched flipped
  - [x] Filters: action, made or missed, team
  - [x] Accuracy page
  - [x] Upload an NBA clip and find plays like it (one play, about 5 to 15 seconds, most of the court visible; shows progress while it runs; if the court can't be read, it says so instead of showing bad matches; only on my computer)
  - [x] Uploads longer than 5 seconds use every 5-second piece, and I can pick which part of my clip to search
  - [x] Make uploads faster on my laptop (for example, read the court on every 3rd frame and fill in between), and check it's still accurate against the slow version
  - [x] Clean up uploads automatically: crop black borders and cut at camera changes (this was done separately for the outside clips in step 5)
  - [x] Tests, doc
- [ ] Step 12: README, demo video and release
  - [ ] README with my 5-on-5 demo video: a screenshot of the side-by-side results with a play button on it, linking to YouTube. I record the app and upload the video myself
  - [x] Two more app screenshots in the README: the player with rings and trails, and the accuracy page. App screenshots can show NBA players
  - [x] Accuracy table in the README
  - [x] Short note in the README on why the app isn't hosted: the library is several GB of NBA video, which is too large for free hosting and isn't mine to repost, and tracking a new clip takes heavy processing
  - [x] How to Run in the README: Windows steps from a fresh clone, tested in a folder outside the repo
  - [ ] GitHub release
  - [x] Tests, doc

## Step 5: go or no-go

An early test ran the matching idea on real NBA movement data (300 plays, three players' paths, with errors added on purpose). It found the right play in the top 5:

| Court error | Right play in the top 5 |
|---|---|
| Near perfect | 98% |
| About 2 ft | 79% |
| About 4 ft | 42% |
| Random | 1.7% |

So the tracking has to be good before the rest is worth building.

- **Go:** typical court error of 2 ft or less, at least 85% of visible players found, and at least 14 of the 20 clips readable.
- **Fix, then check again:** error between 2 and 4 ft. Spend at most two days on smoothing and dropping bad frames.
- **Backup plan:** still over 2 ft after that. Switch the library to TrackID3x3. It's real 3-on-3 video that already has player boxes and IDs, and the camera barely moves, so the court is easy. Steps 6 to 12 stay the same.

## File split

Each file has one job. When a step finishes, I comment the files that step created or changed.

```
hoopzam/
  hoopzam/
    pipeline/
      train_detector.py
      detect.py
      track.py
      court.py
      positions.py
      teams.py
      preview.py
      run_library.py
      upload.py
    core/
      clips.py
      cut.py
      db.py
      match.py
      search.py
    checks/
      tracking_check.py
      evaluate.py
    api.py
  web/
    src/
  notebooks/
  tests/
  docs/
  inspo/
  .github/workflows/tests.yml
  PLAN.md, learningLog.md, README.md, requirements.txt, .env

data folder   (data/ by default, or HOOPZAM_DATA in .env)
  clips/
  labels/
  models/
```

| File | Its one job | Step |
|---|---|---|
| `core/clips.py` | Reads the labels and gives a clean list of plays | 1 |
| `pipeline/train_detector.py` | Trains the detector on Kaggle and scores it on test images | 2 |
| `pipeline/detect.py` | Finds players, referees, the ball and the rim in each frame | 2 |
| `pipeline/track.py` | Links boxes into one path per player | 3 |
| `pipeline/preview.py` | Makes a video with the tracking drawn on it | 3, then 4 and 6 |
| `pipeline/court.py` | Works out where the court is in each frame | 4 |
| `pipeline/positions.py` | Turns pixels into feet on the court | 4 |
| `checks/tracking_check.py` | Measures how accurate the tracking is | 5 |
| `pipeline/teams.py` | Splits players into two teams | 6 |
| `pipeline/run_library.py` | Runs the whole pipeline on every clip | 7 |
| `pipeline/upload.py` | Cleans up an uploaded clip and runs the pipeline on it, one at a time | 11 |
| `core/cut.py` | Cuts clips into 5-second plays that face the same basket | 7 |
| `core/db.py` | Saves and loads plays from SQLite | 7 |
| `core/match.py` | Scores how close two plays are | 8 |
| `core/search.py` | Ranks the library for one play | 8 |
| `checks/evaluate.py` | Compares Hoopzam with the baseline and random | 9 |
| `api.py` | The bridge: gives the page clips, tracking and matches | 10, then 11 |
| `web/src/` | The page: library, player, tracking buttons, side by side | 10, then 11 |
| `notebooks/` | Kaggle notebooks that call the pipeline files | 2, 4, 7 |
| `tests/` | One test file per core file (e.g. `test_match.py`) | each step |

`core/` never needs a GPU, so it can be tested on any computer. Notebooks only call the pipeline files. The real code never lives in a notebook.

## How I'm using AI

- Build the project plan and CLAUDE.md
- Explain each new concept before the code
- Write the code (without comments)
- Review the comments I add
- Write a doc for each step, plus tests for the core logic

For every step:
1. AI explains the new concepts in simple English.
2. AI writes the code, with no comments.
3. I add comments in my own words using a short guide (10 spots at most). AI reviews them once.
4. I run the manual test checklist and the pytest tests.
5. Understanding check: I explain the step in a short paragraph, then answer 2 quiz questions.
6. I write my rough notes in `learningLog.md`.
7. I do the git add, commit and push myself.
8. AI opens the PR and merges it, only after my OK each time.

The goal is that I can explain every file in this project without notes, even though I didn't type all of it.

## Ideas after the MVP

- More games in the library
- Written reasons for a match (e.g. "same screen, same roll")
