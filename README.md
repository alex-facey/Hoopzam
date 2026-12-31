# Hoopzam

Shazam for basketball plays. Upload an NBA clip, and Hoopzam finds other plays where the players moved the same way.
It shows the best match next to your clip, with the players who moved alike lit up in the same colour in both.

![Two NBA plays side by side with matching players in the same colours](docs/images/demo.jpg)

**Demo video coming soon**

*A post up in two different games. I picked this match because it's a good one. [Results](#results) shows how often it gets one right.*

## Why

I used to play basketball and watch a lot of film, You can search clips by player or by shot, but not by how the play actually moved. So if I see a play I like and want to see other teams run it, I have to dig through film by hand. I wanted to build something where you give it one play and it finds the rest.

## Features

- **Upload your own NBA clip** (one play, 5 to 15 seconds, most of the court in view) and find plays like it. On a longer clip you can pick which part to search
- Find more like this: do the same with any play in the library
- Side by side: both clips play together, and the players who moved the same way light up in the same colour
- Player and ball tracking on the video, with team colours and trails
- On/off buttons for every tracking layer
- Filters, like made threes only or one team
- An accuracy page that compares Hoopzam with a basic AI video search and random picks

![The player page, with a ring in the team's colour on every player, trails behind them and a circle on the ball](docs/images/player.jpg)

## Results

How often a result showed the same action as the clip I searched with:

| Method | Results judged the same action | Plays with at least one |
|---|---|---|
| Hoopzam | 19 of 45 | 11 of 15 |
| SigLIP | 11 of 45 | 6 of 15 |
| Random | 5 of 45 | 5 of 15 |

I picked 15 plays at random from three games and took the top 3 results from each method. I judged all 135 results myself, by eye, without knowing which method picked each clip. SigLIP is a basic AI video search that compares how frames look. 15 plays is a small test, so these numbers are a first sign, not proof. [How the test works](docs/09-accuracy-score.md).

![The accuracy page in the app, with the same numbers as the table above](docs/images/accuracy.jpg)

## What I Learned

- Good counts can hide mistakes, like players swapping IDs, so I should actually watch the clips. Drawing the result on the video shows mistakes that the numbers hide.
- A near perfect score can also just mean the test pictures were too similar to the training ones.
- "I don't know" is always better than a guess, because a wrong answer looks like a right one.
- Set the pass rates before you see the score, and never test on the examples used to pick the settings.
- Hide which method is which before judging, because I would favour my own project without noticing.
- It was way harder than I thought, but it's really good with some actions, like post ups, floaters and give and gos. It needs a bigger library.
- Hashing: SHA 256 gives the same fingerprint for the same bytes, and any change gives a different one.
- SQLite: A whole database in one file, with no server to run


## How to Run

These steps are for Windows, in PowerShell. Hoopzam runs on your own computer and doesn't need a graphics card.

**The NBA clips, the tracking and the trained models are not in this repo.** After step 2 the tests run, but the app won't start until you've made the data in step 3. That takes most of a day, and nearly all of it is waiting for Kaggle's free GPU.

### 1. Install the tools

```powershell
winget install -e --id Git.Git
winget install -e --id Python.Python.3.13
winget install -e --id OpenJS.NodeJS.LTS
winget install -e --id Gyan.FFmpeg.Essentials
```

Close PowerShell and open it again, so it can find them. ffmpeg is what opens the clips you upload.

### 2. Install Hoopzam

```powershell
git clone https://github.com/alex-facey/hoopzam.git
cd hoopzam
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install rfdetr==1.14.0 supervision==0.34.2 trackers==2.7.1
cd web
npm.cmd ci
npm.cmd run build
cd ..
```

The second `pip install` is for uploads. Those three packages aren't in `requirements.txt` because they bring in PyTorch, which is big, and the tests don't need it.

Check that it worked:

```powershell
.venv\Scripts\python -m pytest
```

### 3. Get the data

Everything goes in a `data` folder inside the project, which git ignores. To keep it somewhere else, make a file called `.env` with `HOOPZAM_DATA=C:/your-folder` in it, and use that folder instead of `data` below.

**Clips and labels** (about 4.3 GB, from [BARD](https://huggingface.co/datasets/GabrieleGiudici/BARD)):

```powershell
.venv\Scripts\python -c "from hoopzam.pipeline.run_library import *; download_labels('data/labels', GAMES); download_clips('data/clips', wanted_clips('data/labels/dataset_paths.csv', GAMES))"
```

**Trained models.** You train these yourself on [Kaggle](https://www.kaggle.com), which is free. You need a phone-verified Kaggle account and a free [Roboflow](https://roboflow.com) account.

1. Import [02_train_detector.ipynb](notebooks/02_train_detector.ipynb) into Kaggle. Turn on the GPU and the internet, and add your Roboflow key as a Kaggle Secret called `ROBOFLOW_API_KEY`.
2. Run it with Save Version, Save & Run All. It finds the players and the ball, and took me 44 minutes.
3. Do the same with [04_train_court.ipynb](notebooks/04_train_court.ipynb). It finds the court, and took me over 5 hours.
4. From each notebook's output, download `checkpoint_best_total.pth` from the `data/models/detector` or `data/models/court` folder (not the ones ending in `_test`), and put them here:

```
data/models/detector/checkpoint_best_total.pth
data/models/court/checkpoint_best_total.pth
```

**Tracking for the library:**

1. Import [07_run_library.ipynb](notebooks/07_run_library.ipynb) into Kaggle. Set the accelerator to GPU T4 x2, turn on the internet, and add the output of both training notebooks as inputs.
2. Delete the cell with `--test` in it. It checks for my exact model files, so it stops with an error on yours.
3. Run it the same way. The tracking took me about 2 hours for 585 clips.
4. Download `results.zip` into the project folder, then unpack it and build the database:

```powershell
Expand-Archive results.zip data/library
.venv\Scripts\python -m hoopzam.core.db
```

### 4. Start it

```powershell
.venv\Scripts\python -m hoopzam.api
```

Open http://127.0.0.1:5050. Press Ctrl+C in PowerShell to stop it.

Tracking an uploaded clip took 2.5 to 6 minutes on my laptop. The accuracy page won't show any numbers on your computer, because it reads the results I judged by hand on mine.

## Why there's no live demo

The library is several GB of NBA video. That's too large for free hosting, and it isn't mine to repost. Tracking a new clip also takes heavy processing. So Hoopzam runs on your own computer, and the pictures on this page show it working.

## Data and credits

- NBA clips and labels: [BARD](https://huggingface.co/datasets/GabrieleGiudici/BARD). There are no NBA clips or videos in this repo. The app screenshots show NBA players and are only here to show how the app works.
- Training images: [player detection](https://universe.roboflow.com/roboflow-jvuqo/basketball-player-detection-3-ycjdo) and [court detection](https://universe.roboflow.com/roboflow-jvuqo/basketball-court-detection-2) from Roboflow Universe (CC BY 4.0)
- Inspired by [Chalkboarding](https://la.disneyresearch.com/publication/chalkboarding/) (Disney Research, 2016), which searched plays using arena tracking data
