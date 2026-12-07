# FEAT-101: fixes after the first whole video, checked offline (2026-11-29)

Plan: `../plan/FIXES_AFTER_FIRST_VIDEO.md`. No GPU, no deploy, no commit. The fixes are in the pipeline; the first video
was not edited.

## What changed

| Fault | Now |
|---|---|
| 2 A scene queued for a place | all scenes of a video are prepared at once |
| 3 The cutter started cold | it is warmed when pictures with props are asked for; the worker loads SAM 3 on the warm-up and stays 300 s (replaced later the same day: `SAM_IN_PAINTER_CHECK.md`) |
| 5 Props repeated the background | the writer drops a prop the background names, unless the movement goes to a thing; the prompt says so |
| 5b Drawn library things on a painting | none; a movement to a missing thing becomes "cross" or "come in" |
| 6 The name label jumped | its places come from the subject's whole way: one place, else one move; beside the subject first |
| 7 Blurred background, tiny subject | a painting is zoomed no further than medium and never blurred; arriving at a prop ends at 65 % |
| 8 Pink crosses | no sparkles, stars, clouds or leaves over a painting |

## Checks

| Check | Result |
|---|---|
| New tests | seen failing before the change, then passing |
| Modal worker tests | 803 passed, 5 skipped |
| Backend unit tests | 10843 passed, 72 failed, 4 errors; the same failing tests as before these fixes |
| Backend contract tests | 2373 passed, 57 failed, 1 error; the same failing tests as before these fixes |
| Sweep (`fixes_check.py`): 12 test drawings, every movement and view, 288 scenes | label moved once in 25 scenes and more in none; no frame with the label over the subject; the subject never left the frame |
| Same sweep with the old label rule | the label changed place in 92 scenes |
| The first video's story and pictures run through the pipeline again (`whole_video/after_fixes/`) | technical check passed; the second fence and both extra plants and flowers are gone, the flower the bee flies to stays |
| 10 videos, each with another forced failure | 10 of 10 |
| 100 faulty scripts | no broken promise |

## What these checks do not show

- Nothing ran on a GPU. The writer's new prop rule and the cutter's warm-up take effect only after those two apps are
  deployed again; until then the deployed workers behave as before (the old cutter refuses the warm-up, which only
  costs the speed-up).
- The replayed video applies the new prop rule to the stored directions; no model wrote a new story. Its voice is a
  tone. Its fifth scene was never painted, so it still shows the drawn room with its sparkles.
- How long the cutter now keeps a video waiting is not measured.
- Not changed: no looked-up knowledge in the video, the white gaps of the paper cut, and the quality of the story.
