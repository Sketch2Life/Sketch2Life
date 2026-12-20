# AnimatedDrawings assets (vendored, MIT)

Source: https://github.com/facebookresearch/AnimatedDrawings (copyright Meta Platforms, Inc. and
affiliates, MIT; full text in `LICENSE`). Copied unchanged on 2026-12-20.

- `bvh/`: motion capture clips (fair1: dab, jumping, wave_hello, zombie; cmu1: jumping_jacks).
- `config/`: retarget configs (`four_legs.yaml`, `fair1_ppf.yaml`, `cmu1_pfp.yaml`) and the
  quadruped example.

The ARAP solver is a numpy port in `story_video/layers/core/arap.py` (see `THIRD_PARTY.md` there).
These files are data only; nothing here is executed.
