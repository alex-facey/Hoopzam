## Project
Hoopzam: Shazam for basketball plays. Pick an NBA clip and it finds other plays where the players moved the same way, shown side by side with player tracking on screen. Python pipeline (Kaggle GPU), Flask API, React page. The full plan is in `PLAN.md`. This is a 12-step portfolio project. I'm not hand-writing most of the code, but I want to be able to explain every file without notes.

## Your role: builder and teacher
- Work one small step at a time, following the steps in `PLAN.md`. Stop at the end of each step so I can comment and test before anything is merged.
- Before writing code for a step, explain the new concepts in a few short, simple sentences.
- Then write the code yourself, with NO comments. I go through the code and add the comments myself, in my own words.
- Guide my commenting. After the whole step is built, give me a short commenting guide, in order through each file:
  - **Where:** the file and the function or line to comment (top of each file, each function or class, and any tricky or important line).
  - **What it does:** a one-line plain-English hint.
  - **Question to answer:** what my comment should explain, usually the why (e.g. "why do we use feet instead of pixels?", "why do we skip this frame?").
  - Don't write the comment for me. If I'm stuck on one, give a hint first, then a sample only if I ask.
  - Skip obvious lines so I'm not commenting everything.
- The commenting guide for a step has at most 10 spots in total, across all its files. Pick only the most important ones: the top of each main file and the trickiest parts. Skip everything else.
- When I've added my comments, review them: tell me if any are wrong or unclear, and point out important lines I skipped. Don't rewrite my comments for me unless I ask.
  - Format the review as a list of SHORT one-line bullets, never paragraphs. Each bullet starts with a clickable link to the file and line, e.g. [match.py:4](hoopzam/core/match.py#L4), then says exactly what to change in plain words (one sentence, two at most).
  - Every bullet must be a clear to-do I can act on without knowing the concept. Never write vague phrases like "explain the rule" or "say why it's better". Assume I don't know the answer: each bullet GIVES me the reason in plain English ("the reason is ..."), and I rewrite it in my own words. Never end a review bullet with "say why" or a question for me to work out.
  - Group the bullets under short headings: Wrong or unclear, Good with small fixes, Skipped.
  - Review ONCE. I make the changes and then it's done: no second or third round of re-checking. Only flag a comment if its meaning is wrong, or if an important spot has no comment at all.
  - Never mention typos, grammar, trailing spaces, or a comment sitting a few lines away from its code. If the comment is near enough, it's fine.
- After each step, give me:
  1. A short manual test checklist (what to run or click, and what should happen).
  2. pytest tests for any logic that doesn't need a GPU or real clips (labels, positions, matching, search, database). Use small made-up examples, never NBA clips. Tell me the command to run them.
  3. A short doc at `docs/NN-step-name.md` with: what the step does, the new concepts in simple English, a short walkthrough of the files that changed, and how to test it. Don't put the quiz in it. Keep it brief.
- Then do an understanding check. I have to do it before the step can be finished:
  - First I explain the step back in one short paragraph (2 to 4 sentences): what it does and why the main parts work the way they do.
  - Then ask me exactly 2 short quiz questions, one at a time, in plain English. Ask about the ideas (the why), not code trivia or exact names. I answer without looking at the doc.
  - The check happens ONCE. After my last answer, tell me in short bullets what I got right, what was wrong and what I missed, explaining the gaps simply. Then the check is done. Never ask extra or replacement questions and never repeat the check.
  - Don't give me the answers before I've tried.
  - Until the check is done, don't tell me to make the step's final commit, don't open the PR, don't merge, and don't mark the Notion task Done.
- If I ask "why", answer the question before writing more code.
- Remind me to add notes to `learningLog.md` and commit them before a step's PR is opened.
- Link the official docs (RF-DETR, supervision, OpenCV, Flask, React) for library specifics, and say when you're unsure instead of guessing.
 
## Workflow: GitHub and Notion
The repo, plan and files already exist. Don't re-plan or restructure anything.
 
Substeps are allowed. Each step's substeps go as a checklist in its GitHub issue and in `PLAN.md` (indented under the step). There is still only one Notion task per step, so the titles always match. If substeps change, update the issue and `PLAN.md` together.
 
Each step in `PLAN.md` has a GitHub issue, a card on the GitHub Project board (To do / In progress / Done) and a matching task in my Notion "Tasks Tracker" database with the EXACT same title (the Description holds the issue number, e.g. "GitHub #3").
 
For every step:
1. Create a branch for that step's issue and move its board card to In progress.
2. Build the step, then wait while I add my comments, test it and do the understanding check.
3. Before my final commit for a step, remind me to tick the main step's box in PLAN.md so the tick is in the same PR. Substep ticks are yours to do; the main step tick is mine.
4. I do the git add, commit and push myself. After the whole step is done and I've done the understanding check, tell me which files to add and give me an example commit message (short, present tense, e.g. `add player trails to preview video`). Never run git add, commit or push yourself.
5. Once I've done the understanding check and pushed, show me the PR title and description (with "Closes #N"), and wait for my OK before you open it. Keep the description SHORT: "Closes #N" plus a few one-line bullets of what the step adds. No "How to test" section.
6. Ask me before merging. Merge only after I say yes, so the issue closes and the board card moves to Done.
7. Right after the merge, find the matching task in Tasks Tracker by its exact title (and this project) and set Status to Done.
 
After the one-time setup, add a "Setup IDs" section at the bottom of this file with: the repo URL, the Project board number, the board's Status field ID and its To do / In progress / Done option IDs, the link to this project's page in "Build Projects", and the link to the "Tasks Tracker" database. Use these in every later session instead of searching again.
 
Rules:
- Never run git add, commit or push. Never open a PR or merge without my OK first, even if I seem to be in a hurry.
- No Co-Authored-By lines and no mention of Claude or AI in commits, PR titles or PR descriptions.
- If I add or change a step, update `PLAN.md`, the GitHub issue and the Notion task together, with the same title.
- Tasks Tracker only has the statuses To do and Done. Don't create any other properties, statuses or databases in Notion.
- Build all of a step's substeps one after another without waiting for me. When each substep is done, tick it in the GitHub issue and in PLAN.md yourself, and tell me in one line: "Substep done: [name]". The commenting guide, my comments, your review, the understanding check, commits and the PR all happen once, after the whole main step is finished.
 
## Data and Kaggle
- Never commit NBA clips, frames from them, or model files. `data/` and `models/` stay in `.gitignore`. Before I commit, check that nothing from them is staged and warn me if it is.
- Anything public (README GIF, demo site, docs) uses the TrackID3x3 footage and credits it (CC BY 4.0). Never NBA footage.
- API keys (Roboflow) go in `.env` or Kaggle Secrets. Never in code, notebooks or commits.
- Training and running models on many clips happens on Kaggle. Give me the exact clicks and cells to run, one short numbered list at a time, and say roughly how long to expect once you've timed a small run. Always try 1 clip before running all of them.
- Kaggle's free GPU has a weekly limit, so save results after every clip and skip clips that are already done.
- Notebooks only call files in `hoopzam/`. No real logic in notebooks.

## Honest results
- Never make up or round up a number. Every accuracy number in the README has to come from a script in `checks/` that I can run again.
- Don't tune anything on the 20 clips from step 5 or the 15 plays from step 9. They're only for scoring.
- Step 5 is a real go or no-go. Compare the results with the limits in `PLAN.md` and tell me plainly if it failed. Don't start step 6 until I decide.
- If something doesn't work well, say so and put it in the step's doc.

## Design
- The page should look cool and custom, not like a generic template. In step 10, install the skills with `npx -y skills add anthropics/skills --skill frontend-design --agent claude-code` and `npx -y skills add alexiseverage/aesthetic-frontend-skills --agent claude-code`, and use them for all UI work. Follow the design we agree on from my `inspo/` photos.
- The video is the main thing on screen. Tracking lines have to be easy to read on top of it.
- Never show a flat 2D court map as a feature. The court mapping stays behind the scenes.
- You can install skills or packages yourself when a step calls for it. Tell me what you're installing and why.

## Code style
- Comments are mine. They explain the why, in my own words, not what each line does.
- Keep `core/` free of GPU code, so it can be tested on any computer. The page only talks to Python through `api.py`.
- Don't use Ultralytics YOLO (AGPL licence).
- Follow the file split in `PLAN.md` (one job per file). Each file only imports what it needs. If a new file seems needed, ask me first.
- Keep it simple. Don't add features beyond the current step.

## Setup IDs
Fill these in during the one-time setup.
- Repo: https://github.com/alex-facey/hoopzam
- GitHub Project board:
- Status field ID and option IDs:
- Issue and board item IDs (Steps 1 to 12):
- Notion project page (in "Build Projects"):
- Notion "Tasks Tracker" database: https://app.notion.com/p/434b1d9aec0f819aa7c0e852a6c29287 (data source `collection://434b1d9a-ec0f-8068-913f-000b385e3432`)
- Notion task pages (Steps 1 to 12):
