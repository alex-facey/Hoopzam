# Step 12: README, demo video and release

## What it does

Makes the project easy to understand and run for someone who has never seen it: a README with a demo picture, app screenshots, the accuracy numbers and tested install steps. Then a GitHub release, v1.0.0.

## New concepts

- **Picture that links to a video:** a GitHub README can't play a YouTube video, so the demo is a picture with a play button drawn on it, and clicking it opens YouTube. The video isn't up yet, so for now the picture has no link and the README says "Demo video coming soon".
- **Fresh clone:** a new copy of the repo in an empty folder. It only has what is in git, so it shows what my own folder was hiding, like packages I installed by hand.
- **`npm ci`:** installs exactly the versions in `package-lock.json`. `npm install` can change that file.
- **Release:** a named version of the repo on GitHub, tied to one commit. [GitHub docs](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).

## Files

- `README.md`: the front page of the project.
- `docs/images/`: three screenshots of the running app. The play button on `demo.jpg` was drawn on top afterwards, everything else is the real page.
- `tests/test_readme.py`: checks that every file the README links to exists, and that no clips or models are in git.
- `PLAN.md`: the new picture rule. App screenshots can show NBA players. Clips, videos and raw frames still never go in the repo.

The demo picture is a match picked because it looks good, and the README says so.

## Were the install steps tested?

Tested on my laptop, in a fresh clone in a temporary folder:

- Both `pip install` commands, `npm ci` and the page build worked.
- 207 Python tests passed and 1 was skipped, and all 21 page tests passed.
- The labels and one clip downloaded with the README's code. The other 585 clips were not downloaded again.
- The database built from my saved Kaggle results, and the app ran from the fresh clone with my data folder.
- One 5.6 second upload finished in 3 min 48 s, with exactly the same player positions as when I uploaded it in the app.

Not tested:

- **The `winget` installs.** The tools were already on my laptop. Only the package names were checked.
- **Unpacking `results.zip`.** My results were already unpacked.
- **Training and tracking on Kaggle from start to finish.** Those steps are written from the notebooks and my own runs.

## Good to know

- **The Kaggle notebooks download the code from the branches of steps 2, 4 and 7.** If those branches are deleted, the notebooks stop working.

## How to test

```
.venv\Scripts\python -m pytest
```

Then open the README on GitHub, and check that the three pictures show.
