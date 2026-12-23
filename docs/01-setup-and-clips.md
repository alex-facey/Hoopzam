# Step 1: Setup and clips

## What it does

Sets up the project (a private Python install, the package list, and tests that run on GitHub for every push). Then it turns BARD's label file into a clean list of plays for one game, `bkn-vs-det-0022400861`, with free throws and repeated videos removed.

## New concepts

- **venv:** a private Python install for this project, so its packages don't clash with other projects.
- **requirements.txt:** the list of packages the project needs. `pip install -r requirements.txt` installs them all.
- **GitHub Actions:** GitHub runs `.github/workflows/tests.yml` on its own computer after every push and shows a green tick or a red cross.
- **Delimiter:** the character between columns. BARD uses `;` because the actions column is full of commas.
- **`ast.literal_eval`:** the actions column is written as a Python list (`None`, `True`, single quotes), not JSON. This reads it as data without running it as code.
- **File hash (SHA-256):** a fingerprint of a file's bytes. Two files with the same fingerprint are the same video, even with different names.
- **`.env` file:** a small, git-ignored file of settings for this computer only. `python-dotenv` loads it, so the code can ask "where is the data?" without the path being written into the code.

## Where the data lives

By default the clips, labels and (later) model files go in `data/` inside the project, and git ignores that folder. To keep them anywhere else, put `HOOPZAM_DATA=<folder>` in `.env`, which git also ignores. Each computer can use its own folder without changing any code.

My project sits in OneDrive, so I use `HOOPZAM_DATA=C:/hoopzam-data` to stop OneDrive uploading 3 GB of NBA video.

## What I found in the data

- The game has 472 videos on Hugging Face (3.0 GB), but only 246 have labels. Only labelled ones become plays.
- The label file has no repeated paths. The repeats are in the videos: different file names with identical bytes. Among the labelled clips of this game, `282.mp4` and `284.mp4` are the same video.
- 59 labelled clips are only free throws, and 3 more are a free throw plus a rebound. All 62 are dropped. An and-one (shot, foul, free throw) is kept, because it has a real play in it.
- Real result after downloading: **246 labelled, 183 kept** (62 free throws, 1 duplicate). This matches what the Hugging Face file hashes predicted.

## Files

- `requirements.txt`: pytest, huggingface_hub and python-dotenv for now. Later steps add more.
- `.github/workflows/tests.yml`: installs the requirements and runs pytest on every push and pull request.
- `hoopzam/core/clips.py`:
  - `data_dir` reads `HOOPZAM_DATA` from `.env`, or falls back to `data/`.
  - `read_labels` reads the `;` file and keeps one game's rows.
  - `is_free_throw` spots free-throw-only plays.
  - `file_hash` fingerprints a video.
  - `clean_plays` drops free throws, missing files and repeated videos, keeping the first copy, and counts why each play was dropped.
  - Running the file prints those counts.
- `tests/test_clips.py`: tests with a tiny made-up label file and fake video bytes, plus the `data_dir` setting and fallback.

## Get the data

These commands use `data/`. If you set `HOOPZAM_DATA`, swap `data/` for your folder.

Labels (small, from the BARD GitHub repo):

```
python -c "import os, urllib.request as u; os.makedirs('data/labels', exist_ok=True); [u.urlretrieve('https://raw.githubusercontent.com/GabrieleGiudic/BARD/master/'+f, 'data/labels/'+f.split('/')[-1]) for f in ['dataset/dataset_paths.csv','colors/bkn-vs-det-0022400861_color.json']]"
```

Videos (about 3 GB, about 1.5 minutes for me): the `snapshot_download` command in `PLAN.md`, into `data/clips`.

## How to test

```
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hoopzam.core.clips
```

The second command should print `246 labelled, 183 kept`.
