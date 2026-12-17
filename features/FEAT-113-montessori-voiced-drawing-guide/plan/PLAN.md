# FEAT-113 plan: Montessori-grounded, voiced drawing guides for three topics

- **Status:** DRAFT, awaiting the owner's answers (section 9) and approval. No code is written.
- **Branch:** `feature/feat113-montessori-voiced-drawing-guide` (cut from `feature/feat099-cpu-video-engine`).
- **Opened:** 2026-12-13, from the owner's chat.
- **Builds on:** FEAT-097 (recipe engine and 150 recipes), FEAT-099 (one guide for every age), FEAT-100/101
  (knowledge cards and the video pipeline that reads them), the VieNeu TTS worker already used for video narration.

## 1. Goal

Today a drawing guide only says *where to draw the next stroke*. The owner wants each stroke to also **teach**:
what the part is, what it does, how it shows up in daily life, and a short voiced reading of it, so a child
learns the subject while drawing it. The Parent topic choice is narrowed to three topics: **animals, vehicles,
professions**, and each one is grounded in Montessori practice instead of a loose list of nouns.

## 2. What the code does now (read 2026-12-13)

| Area | Fact | Where |
|---|---|---|
| Stroke data | One JSON recipe per subject: `steps[]` with `part`, `instruction_vi` (<= 120 chars) and shape strokes. No knowledge text. | `backend/src/sketch2life/resources/drawing_recipes/vi.<subject>.simple.json` (150 files) |
| Compile | `compile_recipe` turns steps into `stages` (4 to 8) and `parts` of `SvgTopicStrokeGuideV1`. | `domain/drawing_recipe.py`, `infrastructure/svg/recipe_guide.py` |
| Lookup | `build_parent_svg_guide` matches the topic or the adult's idea against recipe aliases; no match answers "no guide". | `application/services/parent_svg_guide.py` |
| Knowledge | 40 `knowledge_cards` (status DRAFT, `facts[]` typed WHAT_IT_IS / PART / USE, `min_age_months`, `sources[]`), used by the video pipeline, **not** tied to drawing steps. | `resources/knowledge_cards/` |
| Topics | 18 catalog topics x 9 subjects; the server rotates 3 of the 18 into the "choose 1 of 3" card. | `resources/parent_topic_catalog_vi_v2.py`, `parent_topic_suggestions.py`, rotation repository |
| App guide | `SketchGuideScreen` + `ProgressiveSvgGuide` show `Bước n / N · instruction_vi` and animate strokes. No audio. | `apps/ui-mobile/src/parent/presentation/` |
| Voice | VieNeu-TTS v3 Turbo exists only as a Modal worker for video narration. The app has no speech playback. | `deployment/modal/srs_v23/language_audio_app.py` |

Gaps this feature closes:

1. Recipe steps carry no knowledge; cards and steps are two unrelated sources.
2. There is no **professions** topic and no human-figure recipe (doctor, teacher, chef, firefighter, police).
3. Ten of the fifteen subjects in the owner's picture already have recipes (cat, dog, chicken, fish, elephant,
   car, bicycle, boat, train, airplane). The five professions do not.
4. Topic selection offers 18 topics; the owner wants three.
5. There is no voice in the guide.

## 3. Scope

**In**

- Three fixed topics: `animals` (Động vật), `vehicles` (Phương tiện), `professions` (Nghề nghiệp).
- A new **guide pack** per subject: recipe + per-step knowledge + overview + daily-life link + recall question +
  voice script, all authored in Vietnamese and reviewed.
- Voice: reading of each step's instruction and knowledge, with replay, speed and mute.
- Selection system: only the three topics, only subjects that have a finished pack.
- **Wave 1 (pilot, this approval):** the 15 subjects in the owner's picture.
  Animals: cat, dog, chicken, fish, elephant. Vehicles: car, bicycle, sailboat, train, airplane.
  Professions: doctor, teacher, chef, firefighter, police officer.
- **Wave 2 (separate approval):** grow each topic to 12 subjects (36 total).

**Out**

- The other 15 topics stay in the catalog file and the database, hidden from new sessions, not deleted.
- Teacher flow, lesson library, video generation and quota.
- AI-written recipes or knowledge at run time (FEAT-097 phase 3 stays unapproved). Everything shown to a child is
  authored and reviewed text; the model never invents a fact for a child.
- Changing the picture style of the drawn strokes (the crayon-colour picture is a style reference only).

## 4. Montessori grounding

The repo already registers two curriculum references (`docs/context/SOURCE_REGISTER.md`): the American Montessori
Society biology-curriculum article and the Montessori Foundation scope and sequence for ages 3 to 12. No Montessori
handbook is stored in the repo. This plan uses those two, plus well-known Montessori methods, and keeps a human
review gate (the register says every authored entry needs qualified pedagogical review).

| Montessori idea | How it appears in the guide |
|---|---|
| **Three-period lesson** (name it, find it, recall it) | Each step *names* the part by voice; after the last stroke the app asks "chỉ cho mình ... ở đâu?" (find) and "đây là con gì?" (recall). Fields `term_vi`, `ask_find_vi`, `ask_recall_vi`. |
| **Nomenclature / parts of** (parts-of-the-animal cards) | One step = one named part; the voice says the part's proper word first. |
| **Classification** (AMS biology) | Overview says the group: animals by body covering and how they move and live; vehicles by land, water, air and by what makes them go; professions as community helpers by who they help. |
| **Needs of living things** (cosmic education) | Animals: food, home, young, sound, movement. Vehicles replace this with: what it carries, where it goes, who drives. Professions: what they do, tool, place, who they help. |
| **Practical life** | Every pack ends with `daily_life_vi` and a `try_at_home_vi` action (watch a pet, count wheels on the street, role-play). |
| **Safety as respect** | Animals: ask the owner first. Vehicles: look both ways, seat belt, helmet. Professions: emergency numbers (verify: police 113, fire 114, ambulance 115). |
| **Follow the child** | Voice is optional and skippable; one idea per step; the child sets speed; no score, no timer. |
| **Depth by age** | Same strokes for every age (FEAT-099). Knowledge is layered: `core` (ages 3+, one short sentence), `more` (5+), `challenge` (7+), shown by the child's profile age. |

## 5. Content model

New file next to each recipe: `resources/guide_packs/vi.<subject>.pack.json`, joined to the recipe by `subject_id`.
The FEAT-097 recipe files stay as they are.

```json
{
  "schema_version": "sketch2life.guide-pack.v1",
  "subject_id": "cat",
  "topic_id": "animals",
  "status": "DRAFT",
  "overview": {
    "what_vi": "Mèo là động vật có vú, mèo mẹ nuôi con bằng sữa.",
    "group_vi": "Nhóm thú: cơ thể phủ lông, có xương sống.",
    "daily_life_vi": "Mèo ngủ nhiều, thích chỗ ấm và yên tĩnh.",
    "safety_vi": "Hỏi chủ mèo trước khi vuốt ve, và vuốt thật nhẹ.",
    "try_at_home_vi": "Cùng quan sát mèo hàng xóm: tai nó xoay về phía nào?"
  },
  "steps": [
    {
      "part": "tai",
      "term_vi": "tai",
      "knowledge": {
        "core_vi": "Tai mèo nhọn và xoay được để nghe tiếng động rất nhỏ.",
        "more_vi": "Mèo nghe được cả những âm thanh cao mà tai người không nghe thấy.",
        "challenge_vi": null
      },
      "voice": { "say_vi": "Đây là tai mèo. Tai mèo nhọn và xoay được để nghe tiếng động rất nhỏ." }
    }
  ],
  "closing": {
    "ask_find_vi": "Con chỉ cho mình tai của chú mèo nào?",
    "ask_recall_vi": "Chú mèo dùng ria để làm gì?",
    "recap_vi": "Hôm nay con đã vẽ tai, ria, mắt, đuôi và học mèo là động vật có vú."
  },
  "facts": [{ "id": "ear", "text": "...", "sources": [{ "title": "...", "url": "...", "checked_on": "2026-12-13" }] }],
  "review": { "reviewed_by": null, "reviewed_on": null, "approved_sha256": null }
}
```

Rules the validator enforces (new, in the domain layer, no framework imports):

- Every recipe `part` has a pack step with the same `part`; step count equals the recipe's.
- Lengths: `core_vi` <= 90 characters; one voice clip <= 30 words and <= 2 sentences; `instruction_vi` stays <= 120.
- Every `knowledge` claim maps to a `facts[]` entry with >= 2 sources and a `checked_on` date.
- `status: APPROVED` needs `reviewed_by`, `reviewed_on` and `approved_sha256` over the file's canonical bytes.
- No claim of speed, size or number unless the fact entry gives the source figure.
- A professions pack uses neutral wording (no "chú/cô" for the role) and no appearance stereotype.
- `voice.say_vi` hash is recorded; a changed text invalidates its audio (section 7).

Single source of truth: the pack's `facts[]` become the knowledge cards' facts for these subjects, so the video
pipeline and the drawing guide cannot disagree. Five professions need new cards or the FEAT-100 grounding gate
will reject their videos.

### Worked example (professions)

| Step part | instruction_vi | knowledge.core_vi |
|---|---|---|
| mũ | Vẽ chiếc mũ bảo hộ tròn trên đầu. | Mũ bảo hộ giữ đầu an toàn khi vào nơi nguy hiểm. |
| vòi nước | Vẽ ống vòi dài cầm trên tay. | Vòi phun nước dập tắt đám cháy. |
| (closing) | | Gặp cháy, người lớn gọi 114. (verify) |

## 6. Selection system change

1. **Catalog v3** (`parent_topic_catalog_vi_v3.py`, new `CATALOG_REVISION`): exactly three topics. A subject is listed
   only when its pack is `APPROVED` (or `DRAFT` in a development build flag), its recipe passes `check_recipe` and,
   for professions, its knowledge card exists.
2. **Topic card:** the "choose 1 of 3" screen shows the three fixed topics. The rotation repository keeps working
   (it receives the same three ids) so the contract stays valid; the refresh action is removed.
3. **Subject suggestions:** from the pack list only. The adult's free-text idea is matched against pack aliases
   using the existing matcher; no match shows "Chưa có hướng dẫn cho chủ đề này" plus the nearest packs, and never
   calls the open-subject AI for a guide.
4. **Old ids:** sessions and drafts that hold an old `topic_id` stay readable (history, library); only new sessions
   are limited to the three.
5. **App visuals:** `topicVisuals.ts` needs an image for `professions`.
6. **Contracts:** additive only. The guide response gains an optional `learning` block and an audio manifest;
   old app builds ignore them. Version bump recorded in an ADR note.

Files to inspect before editing: `parent_topic_suggestions.py`, `parent_topic_rotation_repository.py`,
`parent_custom_topic.py`, `parent_subject_resolution.py`, `modal_open_subject.py`, `topicVisuals.ts`,
`parentSrsBehavior.test.ts`, `parentCalmDesignRound2.test.ts`, `test_layer_profiles.py`.

## 7. Voice

| Option | For | Against |
|---|---|---|
| A. Device TTS (`expo-speech`) | free, offline, no backend change | Vietnamese voice quality and availability differ per phone; the emulator may have none; cannot be reviewed before a child hears it |
| **B. Pre-rendered clips (recommended)** | same voice everywhere; every clip listened to and approved; fixed text so rendering is a one-off batch | needs a GPU batch and storage |

Recommendation: **B, with A as fallback** when a clip is missing or the device is offline.

- Render with the project's VieNeu-TTS v3 Turbo worker (to confirm in phase 5 that it can render a text list in one
  sitting). Wave 1 is about 240 clips (15 subjects x about 8 steps x instruction and knowledge, plus overview and
  closing), each 3 to 8 seconds, roughly 10 to 20 MB.
- File name is the SHA-256 of `voice.say_vi` plus voice id; a manifest maps pack step to clip. Text changed and not
  re-rendered fails validation.
- Clips live in the private media store the video pipeline already uses and reach the app through a short-lived
  signed link from the backend. The mobile app holds no storage credentials. (Rule: no S3, Lightning or Runpod keys
  in mobile.)
- Credits: do a **listening test of 3 clips first**, then one batch after the texts are approved, then stop the
  containers and read the billing report (see the Modal sitting notes).
- Player behaviour: instruction reads when a step opens (toggle in settings, remembered); "Biết thêm" reads the
  knowledge; replay; 0.8x speed; mute; stops on step change, screen leave and app background; captions always shown
  as text; never blocks Next.

## 8. Phases

| Phase | Work | Output | Gate |
|---|---|---|---|
| 0 | Owner answers section 9; collect Montessori sources; write the narration style sheet (tone, length, vocabulary, age depth) and the review rubric | `plan/STYLE_SHEET.md`, source table | owner OK |
| 1 | Pack schema + validator + loader joined to the recipe; guide response `learning` block (tests first) | domain code, contract tests | tests green |
| 2 | Author wave 1: 15 packs; 5 human-figure recipes; 5 profession knowledge cards; sources checked | pack files, rendered pictures | owner review in batches of 5 (as FEAT-097) |
| 3 | Selection system (section 6) | catalog v3, route and test changes | tests green |
| 4 | App: knowledge panel, "Biết thêm", closing questions, age depth, accessibility | screen changes, UI tests | tests green |
| 5 | Voice: 3-clip listening test, pick engine, batch render, manifest, signed links, player with fallback | clips + manifest, player | owner listens to a sample of every topic |
| 6 | Emulator check: one subject per topic end to end (cat, airplane, firefighter) | screenshots, play log in `evidence/` | owner sign-off |
| 7 | Wave 2 to 12 subjects per topic | more packs | separate approval |

## 9. Questions for the owner (recommendation first)

1. **Wave 1 list:** use exactly the 15 subjects in the picture? *Recommended: yes.* Say which to swap if not.
2. **Montessori source:** no handbook is in the repo. Use the two registered references and have a qualified person
   review? Or do you have a specific curriculum file (an album or a Vietnamese Montessori textbook) to follow
   instead? *Recommended: send the file if you have one; otherwise the two references.*
3. **Voice:** pre-rendered VieNeu clips with device voice as fallback? *Recommended: yes.*
4. **Autoplay:** read the instruction automatically when a step opens, and read "Biết thêm" on tap?
   *Recommended: yes, with an off switch.*
5. **Free-text subject:** limit to subjects that have a pack, no AI-made guide? *Recommended: yes.*

## 10. Acceptance criteria

- AC1: a new Parent session can start from exactly three topics; no other topic id is accepted by the topic route
  for a new session; old sessions still open.
- AC2: every listed subject has a recipe that passes `check_recipe`, a pack that passes the validator, and 4 to 8 stages.
- AC3: every step has a `core` knowledge sentence and a voice script; the overview has group, daily-life and
  safety; the closing has a find question and a recall question.
- AC4: every fact has two or more sources with `checked_on`; an `APPROVED` pack has a reviewer and a matching hash.
- AC5: every voice script has a clip whose hash matches its text; editing a text without re-rendering fails the check.
- AC6: the player starts, replays, mutes and changes speed; a step change, leaving the screen or backgrounding the
  app stops the audio; with no clip or no network it falls back to device speech or silent text.
- AC7: an older app build still receives a valid guide response (contract test).
- AC8: professions topic works for the five wave-1 professions, including its knowledge card for video.
- AC9: `python tools/validate_repository_security.py` passes; no credential or child data in packs, clips or evidence.
- AC10: emulator evidence for cat, airplane and firefighter: screens per step, audio playing, closing questions.

## 11. Risks

| Risk | Handling |
|---|---|
| Wrong animal, vehicle or job fact | authored only, two sources per fact, human review, no run-time generation |
| Vietnamese TTS mispronounces a term or number | listening test first; write numbers and terms the way they are spoken; re-render after fixes |
| Human-figure recipes are hard for ages 3 to 4 | build from circles, rectangles and arcs as FEAT-097 does; owner reviews pictures before any text work is wasted |
| Professions videos rejected for lack of cards | five cards written in phase 2 |
| Narrowing to three topics breaks tests and saved drafts | read-only support for old ids; update tests in phase 3 |
| 522 uncommitted files from the previous branch are in this tree | commit only FEAT-113 paths; never `git add -A` |
| GPU cost | one batch after text approval; stop containers; read the billing report |
| Child overload (too much text) | one idea per step, `core` only for ages 3 to 4, everything skippable |

## 12. Not covered yet

Implementation, GPU use, audio storage change, SRS change, commit, push, merge. Each needs the approval recorded in
`approvals/TASK_APPROVAL.md`.
