# Voice clip quality pass (2026-12-15)

Measured, not listened to: the score is `tools/guide_audio_quality.py` (lower is cleaner). Owner confirms by ear.

- Library clips: 395; missing audio: 0.
- Flagged rough before: 44 of 415 (one of them an orphan wav no guide uses). Rough after, among clips a guide uses: 0.
- Cause: random sampling, first take kept. Fix: best of 6 takes at temperature 0.5, fades, peak ceiling.
- Old takes kept in a local folder beside the audio folder (outside the repo).

| clip | before -> after |
|---|---|
| 01c00a0fa5 | 0.38 (hf90) -> 0.21 (clean) |
| 1353ca206d | 0.74 (clipped) -> 0.17 (clean) |
| 1c67517127 | 1.00 (hf90) -> 0.14 (clean) |
| 1f531a43f0 | 0.24 (hf90) -> 0.08 (clean) |
| 208eec59c1 | 0.52 (abrupt-start) -> 0.16 (clean) |
| 24106f406c | 0.70 (clipped) -> 0.14 (clean) |
| 268c8e8fdc | 0.43 (hf90,flat90) -> 0.20 (clean) |
| 2af987f170 | 0.33 (abrupt-start) -> 0.13 (clean) |
| 3bb445c89e | 0.19 (abrupt-start) -> 0.06 (clean) |
| 411e4b4100 | 0.24 (flat90) -> 0.15 (clean) |
| 431ef660c8 | 0.42 (hf90) -> 0.12 (clean) |
| 43b660659c | 0.22 (flat90) -> 0.16 (clean) |
| 4576181369 | 0.22 (flat90) -> 0.16 (clean) |
| 490dee53fc | 0.60 (clipped) -> 0.07 (clean) |
| 53727cf722 | 0.20 (flat90) -> 0.10 (clean) |
| 55bf26aae3 | 0.63 (hf90) -> 0.11 (clean) |
| 60d51ec7ed | 0.41 (hf90,flat90) -> 0.13 (clean) |
| 64629f7b11 | 0.64 (clipped) -> 0.06 (clean) |
| 6b5c65047c | 0.70 (hf90,flat90) -> 0.16 (clean) |
| 6cf44d9229 | 0.30 (hf90) -> 0.13 (clean) |
| 73330c1820 | 0.30 (flat90) -> 0.20 (clean) |
| 8179526b82 | 0.32 (abrupt-start) -> 0.10 (clean) |
| 825e38ef10 | 1.00 (hf90,flat90) -> 0.22 (clean) |
| 8b15e0bad2 | 0.44 (hf90,abrupt-start) -> 0.11 (clean) |
| 8b6d9da092 | 0.57 (clipped) -> 0.05 (clean) |
| 8b8015e50d | 0.23 (flat90) -> 0.15 (clean) |
| 911231b4ef | 0.25 (flat90) -> 0.15 (clean) |
| 9305f19621 | 0.59 (clipped) -> 0.06 (clean) |
| 9695401b4f | 0.68 (clipped) -> 0.13 (clean) |
| 9faf8e10c9 | 0.60 (clipped) -> 0.11 (clean) |
| a0e482e55e | 0.20 (flat90) -> 0.11 (clean) |
| a8da651f7d | 0.27 (abrupt-start) -> 0.09 (clean) |
| afb9d13a70 | 0.63 (clipped) -> 0.06 (clean) |
| b468f5176f | 0.66 (hf90) -> 0.11 (clean) |
| bb479b5714 | 0.64 (clipped) -> 0.12 (clean) |
| beb0de10aa | 0.62 (clipped) -> 0.09 (clean) |
| c282097e2a | 1.10 (hf90,flat90) -> 0.14 (clean) |
| c40cd6ee3a | 0.67 (clipped) -> 0.11 (clean) |
| cb18aa0d7d | 0.56 (clipped) -> 0.04 (clean) |
| ccc0879839 | 0.61 (clipped) -> 0.13 (clean) |
| d04d1b7c4f | orphan, not used by any guide |
| eeac85e169 | 0.24 (flat90) -> 0.16 (clean) |
| f45f34dc77 | 0.65 (clipped) -> 0.11 (clean) |
| fe12f73d1b | 0.30 (hf90,flat90) -> 0.17 (clean) |
