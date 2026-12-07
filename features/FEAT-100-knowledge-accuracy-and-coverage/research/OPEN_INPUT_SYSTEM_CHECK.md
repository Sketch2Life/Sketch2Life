# FEAT-100: what happens today when the topic or subject is typed freely (2026-11-28)

Read from the code of this branch; run offline with `../evidence/open_input.py` (`.json`). No model, database, app,
Modal or device run. The 31 subjects and 3 topics are invented examples.

## 1. Step by step

| Step | Today for something outside the catalog | Where |
|---|---|---|
| Typed topic | **no subject card at all** (`CUSTOM_INPUT_REQUIRED`) in 3 of 3 | `parent_topic_suggestions.py` (`drawing_subject_set`) |
| AI subject suggestions | none; the worker `parent.topic-subjects.suggest` is retired from dispatch | `workloads.json` |
| Typed subject, catalog topic, unknown name | `NEEDS_CLARIFICATION`; the app goes on only for `ON_TOPIC` | same service; `useParentController.ts` |
| Typed subject needing the model | refused with 503 unless local/test, `modal_dev` and a flag that is off by default | router `_require_topic_ai` |
| Drawing guide | 8 of 31 get one; the others get "Chưa có mẫu nét vẽ" (the adult can go on) | `parent_svg_guide.py`, `sketchGuideFlow.ts` |
| Knowledge | a draft card for 5 of 31, **approved for 0**; the model writes and judges its own facts, no source | `learning_request.py`, `learning_story.py` |
| Too few facts | the whole story fails (`LEARNING_FACTS_UNAVAILABLE`) | `_draft_facts` |
| Script breaks a rule three times | the whole story fails (`LEARNING_SCRIPT_INVALID` or the rule) | `generate_learning_story` |
| Subject holding a listed word ("khẩu súng", "điếu thuốc lá") | every line naming it is refused, so the story can only fail, after the model has run | `has_banned_word`, `check_script` |
| Activities | with no matching lesson the model drafts them; if none passes the gate, an error | `parent_activity_suggestions.py` |
| Video | made for any subject; 8 of 31 have their own movement, others move by the family read from the drawing or stay still; places and things are fixed lists | `layers/engine.py`, `layer_stage.py` |
| Drawing off the chosen topic | not detected (`../evidence/PROFILE_AND_TOPIC.md`) | |

## 2. Fault: the typed subject is replaced by another one

Under the topic "Động vật", an alias found inside the typed words counts as a match, and the app writes the catalog's
name over what the adult typed (`setIntendedDrawingSubject(result.normalized_subject ?? proposed)`). That name then
goes to the drawing guide and, when the idea is empty, into the idea sent with the story.

| Typed | Written instead |
|---|---|
| cá sấu | con cá |
| con cá voi | con cá |
| con bọ ngựa | con ngựa |
| con ngựa vằn | con ngựa |
| con chó sói | con chó |
| con mèo máy Doraemon | con mèo |

Matching also ignores accents, so "quả cà tím" and "cái ca uống nước" are refused as "cá". The confirmed subject of the
drawing analysis is a separate value; this was not traced through a whole run.

## 3. A source for lookups (read 2026-11-28 through a web-reading helper)

- Rate limits ([Wikimedia APIs/Rate limits](https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits), new in 2026
  and may change): 200 requests a minute for a bot with a compliant User-Agent, 10 without one, at most 3 at once
  advised; 429 with `Retry-After` beyond.
- A compliant User-Agent names a contact address or URL. The owner picks a project one; no personal address by default.
- Text is mostly CC BY-SA 4.0: name the page and licence where it is shown
  ([content reuse](https://www.mediawiki.org/wiki/Wikimedia_APIs/Content_reuse), seen as a search summary).
- Vietnamese page summaries asked for 10 subjects: all 10 exist (Tê giác, Sầu riêng, Đàn bầu, Bánh chưng, Máy xúc,
  Bọ ngựa, Cá sấu, Sứa, Doraemon, Cầu vồng). "Máy xúc" answers under the title "Máy đào"; the Bọ ngựa page is the
  insect order; the Doraemon page is about the manga. So the page must be checked against what the child means.
- Ten subjects are not a coverage measure, and whether each page holds child-level facts was not checked.

## 4. Time

Measured earlier (FEAT-094 M5, M6; dev Modal): a story with a cold Qwen took 454 s (model load 192 s, writing 25 s),
later 258 s and 227 s. Activity drafting took 282 to 446 s on the older runtime (FEAT-093 M0). Nothing was measured
for lookup, extraction or a second check.
