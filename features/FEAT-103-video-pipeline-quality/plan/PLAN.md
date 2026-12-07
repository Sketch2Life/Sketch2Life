# Video Pipeline Quality Implementation Plan (FEAT-103, revision 1)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task by task.
> Steps use checkbox (`- [ ]`) syntax.

- Status: AWAITING_APPROVAL (`../approvals/TASK_APPROVAL.md`); nothing implemented
- Request (owner, 2026-11-29, verbatim): "lên plan fix tiếp cái vid" and "fix cái pipeline nha, fix vid offline ko
  đc phép" (plan the next video fixes; fix the pipeline, never a video by hand)

**Goal:** a video made from a new drawing, through the app, moves while it talks, shows what the story says and keeps
one picture style.

**Architecture:** every change is in a stage the app runs: writer and director (Modal), fact builder, scene planner,
renderer, picture studio (backend), painter words (Modal). The renderer reports what can be counted, so acceptance is
read from the pipeline's own log of a fresh run.

**Tech stack:** Python (backend, Modal workers), pytest. No new library, model or service.

**Spec:** SRS v2.7-draft (`../../FEAT-063-system-architecture-rearchitecture/artifacts/`), plus the unsigned FEAT-099
and FEAT-101 amendment drafts. `ltx` stays the default and the pipeline stays off outside `dev`.

## What is wrong, and where it comes from

Evidence: `../evidence/FINDINGS.md`.

| # | Seen in the last videos | Cause in the pipeline | Task |
|---|---|---|---|
| A | The subject stands still: 93 % and 98 % of scenes 2 and 3 | a name label lasts to the end of its scene and holds the subject (`renderer._pose`) | 2 |
| B | "lắc râu", "mỉm cười và ngủ" are told, nothing happens | a story sentence gets no event (`layer_scene.plan_scene` skips beats without a fact) | 3, 4 |
| C | "đáp xuống một bông hoa" and the subject never reaches it | a goal exists only for a prop, and is the first prop by side, not the named thing (`setting._standing`) | 5 |
| D | "Tranh của con có hai cái râu" in the middle of a story | the fact builder writes picture sentences (`story_knowledge.observation_facts`) | 6 |
| E | The name label in nearly every scene, once over a prop | label places avoid only the subject and the taught part | 7 |
| F | One flat drawn scene with pink crosses among paintings | an unchecked painting is not looked at again; the fallback is the drawn set with its effects | 8 |
| G | Every background has the same brown strip | the painter words ask for "its far edge a straight quiet line" | 9 |

## Global constraints

- No video, frame or story is edited or assembled by a script of ours. Replays of stored answers are tests only.
- The child's drawing is moved from its own pixels and is never repainted.
- Knowledge never blocks a story; no lookup, deploy, GPU run, commit or push without the owner's yes.
- Teaching text stays word for word; a changed motion never drops a fact.
- Made-up drawings only. No new test failure against the last commit (`feat/feat099` head).

## Review focus

1. A subject with no known family (a house, a cup): it still moves gently, and never "walks" or "flies".
2. A sentence that negates an action ("con bướm không bay nữa"): no flying.
3. A story whose goal thing the writer also puts in the background: one copy on screen, never two.
4. All paintings of a video fail: the video is made, in one drawn style, without decoration crosses.
5. A very short scene (under 3 s) with a label: the label still shows and the subject still moves.

## Tasks

Paths are under `backend/src/sketch2life/` unless they start with `deployment/`. Each task: failing test first, then
the change, then the task's tests green.

### Task 1: the renderer says what it showed

- Modify `infrastructure/story_video/layers/renderer.py` (`RenderReport`), `layers/engine.py`
- Produces `RenderReport.still_ms: int`, `goals_asked: int`, `goals_reached: int`, `labels_over_thing: int`; the
  engine logs one `video_scene_quality` line per scene with these, the background source and the picture sentences
- A second counts as still when the subject's drawn box changes by under 1 % of the frame height in it
- Tests `backend/tests/unit/test_video_layers_quality.py`: `test_a_held_scene_counts_its_still_time`,
  `test_a_reached_goal_is_counted`, `test_the_quality_line_has_no_story_text`

### Task 2: a label no longer freezes the subject

- Modify `renderer._pose`: only an event with boxes or a picture holds the subject, for at most `_HOLD_MS = 2_500`;
  a name label holds nothing and is shown for at most `_LABEL_MS = 3_000`
- Tests `test_layer_renderer.py`: `test_a_name_label_does_not_hold_the_subject`,
  `test_a_part_is_held_for_at_most_the_hold_time`, `test_a_staged_stay_scene_still_moves` (pose differs between
  frames 1 s apart in the second half), `test_a_short_scene_shows_its_label_and_moves`

### Task 3: story sentences move the subject

- Modify `domain/layer_scene.py` (`MOTIONS`, `plan_scene`), `renderer._pose`
- Produces `gesture_of(text: str, family: str | None) -> str | None`; closed table: nhảy `hop`; bay, vỗ cánh `float`;
  bơi `float`; lắc, rung `shake`; ngủ, nằm yên `sleep`; ngửi, cúi, gật `nod`; đung đưa `sway`; xoay vòng `spin`.
  New motions `shake`, `sleep`, `nod` move the whole drawing, so they need no cut part. `Subject` gains
  `family: str | None`; flying words need `wings`, swimming words need `swim`
- A beat without a fact yields a `move` event only when its gesture is not `None`; a teaching event keeps its time
- Tests `test_layer_scene.py`: `test_a_story_sentence_with_a_gesture_moves`, `test_a_negated_action_moves_nothing`,
  `test_a_fly_word_for_a_house_moves_nothing`, `test_a_gesture_never_replaces_a_fact`; `test_layer_renderer.py`:
  one frame test per new motion

### Task 4: the writer tells what can be shown

- Modify `deployment/modal/srs_v23/video_director.py`: the request lists the showable actions; a scene whose story
  sentences have none gets the problem `ACTION` and is rewritten (at most `MOST_REWRITES`); a remaining one is kept
- The table is one constant in each side; a test keeps them equal (as for the places)
- Tests (worker suite): `test_the_prompt_lists_the_showable_actions`,
  `test_a_scene_without_a_showable_action_is_written_again`, `test_it_is_kept_after_the_last_try`

### Task 5: the thing the story goes to is on screen

- Modify `layers/setting.py` (`_standing`), `domain/layer_stage.py`, `video_director.py`
- `_standing(...)` takes `goal_thing: str | None` and returns the target of the prop whose `name_en` names it
- Director: a movement to a thing requires that prop; when the background does not name the thing, code adds the prop;
  when it does, the problem `GOAL` asks for a rewrite; a remaining one keeps only the scene's facts
- Tests: `test_the_goal_is_the_named_prop`, `test_no_prop_of_that_name_means_a_movement_without_a_goal`,
  `test_a_missing_goal_prop_is_added`, `test_a_goal_painted_in_the_background_is_rewritten`

### Task 6: facts that do not talk about the picture

- Modify `application/services/story_knowledge.py`: part sentence `"{Name} của con có {part}."`; when fewer than
  `MIN_FACTS`, the closing sentences are `"Mình cùng ngắm {name} nhé."` and `"{Name} thật đáng yêu."`
- The two wordings are the owner's decision (below)
- Tests `test_story_knowledge.py` updated: no observation fact matches the director's `_ABOUT_THE_PICTURE` or
  contains "tranh"

### Task 7: labels

- Modify `domain/layer_scene.py` (the subject's name is labelled once, in the first scene) and `renderer._label`
  (`avoid: Sequence[Rect]` holds the props; a place over one is used only when none is free)
- Tests: `test_the_name_is_labelled_once`, `test_a_label_keeps_off_a_prop`,
  `test_a_label_with_no_free_place_is_counted`

### Task 8: one picture style

- Modify `layers/painted.py` (a check that fails is asked once more before the picture is given up),
  `layers/engine.py` and `setting.py` (a scene without a painting takes an accepted painting of the same video, same
  place first, seen from another distance; a pipeline video never draws decoration effects)
- Tests: `test_an_unanswered_check_is_asked_again`, `test_an_unpainted_scene_borrows_a_painting`,
  `test_with_no_painting_at_all_the_drawn_set_has_no_decoration`

### Task 9: the painter's ground

- Modify `deployment/modal/srs_v23/video_pictures.py` (`_BACKGROUND`): "The lower third is open ground or floor with
  room to stand, painted like the rest of the scene, with no drawn line or band across it."
- Test: the prompt has that sentence and no "straight quiet line". Its effect shows only in task 10.

### Task 10: proof through the app (needs the owner's yes)

- [ ] Deploy `language_audio_app.py` and `flux_image_app.py` to Modal `dev`
- [ ] Local stack with `SKETCH2LIFE_STORY_PIPELINE=true`, `SKETCH2LIFE_STORY_VIDEO_ENGINE=layers`; apply the
  knowledge migration
- [ ] The owner signs in on the emulator; 10 stories on new made-up drawings up to the story screen, counted for
  picture talk, scenery props, missing goals and rewrites
- [ ] 3 whole videos in the app (butterfly, car, dog), played in the app; quality lines saved to the evidence
- [ ] Stop the containers; read the billing report
- Ceiling: 45 L40S minutes, about USD 2. An estimate: earlier single videos took 14 to 18 minutes with cold starts,
  here all runs share one warm sitting. At the ceiling the runs stop and the owner is asked

## Acceptance (task 10, from the pipeline's own log)

| # | Check |
|---|---|
| 1 | 3 of 3 videos made by the app with no step outside it |
| 2 | every scene: subject still for at most 30 % of its time |
| 3 | every movement to a thing reaches it; no scene shows a thing twice |
| 4 | 0 story or fact sentences about the picture in the 10 stories |
| 5 | the name labelled once a video; 0 labels over a prop |
| 6 | every scene painted, or showing a painting of the same video; 0 decoration crosses |
| 7 | the owner watches the three videos and says yes or names faults |
| 8 | no new test failure |

A failed check is fixed in the pipeline and shown by another fresh run, inside the ceiling or after a new yes.

## Not in this revision

- **Wings and legs that move on their own.** No cutting route has passed its bar (FEAT-099 `evidence/parts_bench/`).
  Next revision: cut the subject's parts with the SAM 3 already loaded in the painting worker, then measure again.
- **Real knowledge** (a stronger story): the lookup is built but needs the owner's yes and a contact address.
- Waiting times for a GPU; the voice (still not listened to).

## Decisions for the owner

1. Approve tasks 1 to 9 (offline: no GPU, no cost).
2. Wording of task 6: as written, or other.
3. Task 10 and its ceiling: now, or asked again after task 9.
4. Real lookups: yes with a contact address, or not yet.
