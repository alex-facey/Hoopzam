# Learning Log

- reading in chunks keep memory usage low
- checking labels is instant but hashing reads the whole video
- SHA-256: same bytes give the same fingerprint and any change gives a different one
- "What if two different videos have the same bytes?": If bytes are identical its the same video, it is practically impossible with SHA-256, because there are 2²⁵⁶ possible fingerprints.
- Kaggle data/GPU, Roboflow
- do a tiny test before the long training, so you find mistakes in minutes and not after an hour
- looka t actual frames and next possibilities to write a rule that will constrain overly confident guesses that are out of context
- good counts can hide mistakes liek players swapping ID's so I should acctually watcj the video clips
- A near perfect score can also jsut mean the test pics were too similar to training ones
- Drawing the result on the video shows mistakes that the numbers hide
- Set conditions/pass rates before you see the score
- Evaluate results by human eye 
- idk is always better then a gues sbc a wrong answer looks like a right one
- every test has a blind spot (hidden players)
- save as you go on long runs(checkpoints)
- SQLite: a whole database in one file with no server to run
- A play with only a few comparable players looks very alike unless missing moments cost something