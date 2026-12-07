# FEAT-101 P0 trials

Run once on 2026-11-28; results in `P0A_RESULTS.md`. Deploying and running need the owner's yes for each sitting.

## P0a: quality (`p0a_trials.py`)

Needs the `qwen-worker`, `paint-video-pictures` and `cut-drawing-parts` functions of the working tree deployed.

```powershell
modal deploy deployment/modal/srs_v23/language_audio_app.py --env dev
```

```powershell
modal deploy deployment/modal/srs_v23/flux_image_app.py --env dev
```

```powershell
modal deploy deployment/modal/srs_v23/part_segment_app.py --env dev
```

```powershell
backend/.venv/Scripts/python.exe features/FEAT-101-ai-knowledge-video-pipeline/evidence/p0/p0a_trials.py
```

It asks the Director for 10 made-up subjects; asks the reviewer about 50 planted false sentences and the same scripts
without them; paints 20 pictures from the directions; asks the picture check about them and about faults planted on this
computer (letters, blocked middle, a second thing, wrong words); and cuts every painted prop with SAM 3 and by its
paper. It writes `results/p0a_report.json`, the pictures and both cut-outs. No new step starts after 60 minutes. The estimate of about 40 L40S minutes
is the plan's, not a measurement.

A person judges: whether the stories are right, whether the pictures match their words, which cut-outs are clean, and
which painting model to use.

## Second painting model (`pipeline_trials_app.py`)

```powershell
modal run deployment/modal/srs_v23/pipeline_trials_app.py::fetch_flux2
```

```powershell
modal run deployment/modal/srs_v23/pipeline_trials_app.py::try_flux2 --batch 1
```

The same command with `--batch 4` (several prompts together) and with `--width 1024 --height 576` (smaller background)
covers speed items F2 and F3 for this model. Each run saves its pictures and `times.json` (load time, paint time, peak
memory, model revision).

## Not written yet

| Trial | Why | When |
|---|---|---|
| Q4 several prompts in one Qwen call, Q6 draft tokens | variants of the live Qwen engine | if script times miss the targets |
| C2 cutting on the painting GPU, K2 memory snapshots | changes to the live apps | if cold or cut times miss the targets |
