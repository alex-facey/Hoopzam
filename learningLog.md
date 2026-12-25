# Learning Log

- reading in chunks keep memory usage low
- checking labels is instant but hashing reads the whole video
- SHA-256: same bytes give the same fingerprint and any change gives a different one
- "What if two different videos have the same bytes?": If bytes are identical its the same video, it is practically impossible with SHA-256, because there are 2²⁵⁶ possible fingerprints.
- do a tiny test before the long training, so you find mistakes in minutes and not after an hour
