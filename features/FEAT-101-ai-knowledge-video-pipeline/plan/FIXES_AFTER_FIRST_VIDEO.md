# Fixes after the first whole video (2026-11-29)

Faults 2, 3, 5, 6, 7 and 8 of the list given to the owner, from `../evidence/whole_video/RESULTS.md`. Each is fixed in
the pipeline, so that every generated video behaves so; the first video is not edited. Offline only: no GPU, no deploy,
no commit.

| # | Fault | Cause found in the code | Fix | Accepted when |
|---|---|---|---|---|
| 2 | A scene waits for a place in the queue | `_AT_ONCE` is 4, a video has more scenes | prepare all scenes at once | `parallel` covers the most scenes a video has |
| 3 | The cutter starts only when a video waits for it | no warm-up; the worker refuses one; it stops after 120 s | warm it when pictures with props are asked for; the worker loads SAM on `{"warmup": true}` and stays 300 s | the studio sends one warm-up before the cut; the worker route accepts it |
| 5 | A prop repeats a thing of the background | nothing compares them | the writer drops a prop the background names, unless the movement goes to it; the prompt says so | the fence and plant of the first story are dropped, the flower it flies to stays |
| 5b | (follows from 5 and from scenes without props) drawn library things appear on a painting | drawn things stand in whenever a scene has no props | none on a painted background; a movement to a missing goal becomes a movement that needs none | no drawn thing on a painted scene; the subject still moves |
| 6 | The name label jumps | the first free place is chosen anew for every frame | an event's place is chosen from the whole way of the subject and pushed inside the frame; one move to a second place when no single place stays off the subject | a label keeps one place where one is free all along, else moves once, never back |
| 7a | A blurred background | a "close" view zooms 1.7 times and blurs, also a painting | a painting is zoomed no more than a medium view and never blurred | a painted close scene is sharp |
| 7b | The subject ends very small | going to a thing ends at 30 % of the size, meant for a far drawn home | on a painting it ends at 65 % | end size on a painted scene is 0.65 |
| 8 | Pink crosses over every scene | the sparkle effect is drawn over the painting | no decoration effect (sparkles, stars, clouds, leaves) over a painting; bubbles, dust and rain stay | a painted sparkle scene has no effect drawn |

Not in scope: knowledge in the video (needs the owner's yes for real lookups), white gaps left by the paper cut
(depends on whether SAM leaves them), story quality (needs a GPU run).
