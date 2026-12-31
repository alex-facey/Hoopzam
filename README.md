# Hoopzam

Shazam for basketball plays. Pick a play, and it finds other plays that moved the same way.


## Why

I used to play basketball and watch a lot of film. You can search clips by player or by shot, but not by how the play actually moved. So if I see a play I like and want to see other teams run it, I have to dig through film by hand. I wanted to build something where you give it one play and it finds the rest.

## Features

- Find more like this: pick a clip and get the plays that moved the most like it
- Side by side: both clips play together, and the players who moved the same way light up in the same colour
- Player and ball tracking on the video, with team colours and trails
- On/off buttons for every tracking layer
- Filters, like made threes only or one team
- Upload your own NBA clip (one play, 5 to 15 seconds, court visible) and find plays like it, when running Hoopzam on your own computer
- An accuracy page that compares Hoopzam with a basic AI video search and random picks

## Results

How often a result showed the same action as the clip I searched with:

| Method | Results judged the same action | Plays with at least one |
|---|---|---|
| Hoopzam | 19 of 45 | 11 of 15 |
| SigLIP | 11 of 45 | 6 of 15 |
| Random | 5 of 45 | 5 of 15 |

I picked 15 plays at random from three games and took the top 3 results from each method. I judged all 135 results myself, by eye, without knowing which method picked each clip. SigLIP is a basic AI video search that compares how frames look. 15 plays is a small test, so these numbers are a first sign, not proof. [How the test works](docs/09-accuracy-score.md).

## What I Learned

*I'll update this section each time I work on it.*

## How to Run/Use

*Added when the first version is ready.*

## Data and credits

- NBA clips and labels: [BARD](https://huggingface.co/datasets/GabrieleGiudici/BARD). No NBA footage is stored in this repo.
- Training images: [player detection](https://universe.roboflow.com/roboflow-jvuqo/basketball-player-detection-3-ycjdo) and [court detection](https://universe.roboflow.com/roboflow-jvuqo/basketball-court-detection-2) from Roboflow Universe (CC BY 4.0)
- Demo footage: [TrackID3x3](https://github.com/open-starlab/TrackID3x3) (CC BY 4.0)
- Inspired by [Chalkboarding](https://la.disneyresearch.com/publication/chalkboarding/) (Disney Research, 2016), which searched plays using arena tracking data
