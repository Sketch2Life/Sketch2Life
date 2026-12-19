# FEAT-118 — Teacher lesson slides built from blocks, with the drawing guide and a read-only view in the Parent app

## 1. Owner's request (2026-12-19, in chat)

Make the Teacher lesson slides better: they should carry real knowledge, be easy for a teacher to use, take in the
drawing guide, be varied and customisable. The Parent mobile app must be able to view the same lesson slides
(view only, no editing). The owner chose option A (slides made of blocks), full phase 1.

## 2. Today

- `LessonPresentation` slides hold a title, one text field and at most one picture. All slides look alike.
- "Create from activities" copies the title and description of each plan activity. No knowledge, no strokes.
- The voiced drawing guide (FEAT-113 packs: overview, per-part photos with rings, clips, questions, vocabulary, safety)
  lives only in Guide Studio. Nothing links it to slides.
- The Parent app builds its own slides (FEAT-117) from the lesson fields only.

## 3. Changes

### A. Contract (backend)

Each slide gains three optional fields, so old slides read unchanged:
`layout` (TEXT default | TITLE | PHOTO_TEXT | OBSERVE | DRAW_STEPS | CLIP | QUESTIONS | VOCAB | SAFETY),
`blocks` (max 8) and `notes` (teacher notes, max 1000 characters).

Block types: TEXT, BULLETS, PHOTO (guide photo with rings and credit), CLIP (guide clip with credit),
DRAW_STEPS (stroke steps), QUESTIONS, VOCAB, SAFETY.

New operation `SET_SLIDE_CONTENT` (layout, blocks, notes). `ADD_SLIDE` takes the same three fields as optional.
Revisions, ETag, idempotency and the 50-operation cap are unchanged.

### B. Build from the drawing guide (backend)

- `GET /v1/lesson-occurrences/{id}/presentation/guide-slides` lists the subjects that have a pack;
  with `?subject_id=&age_group=` it returns the slides (not saved). The web client saves them with the normal revision call.
- Slides built: introduction, observe, one slide per part, drawing steps, questions for the age group, vocabulary,
  safety, recap with riddle. Every slide carries speaker notes. Photo and clip credits are copied into the blocks.

### C. Parent app, view only

- `GET /api/parent/v1/lessons/{lesson_id}/slides` returns slides in the same block format. Access follows the
  parent's existing lesson access. The slides are built from the lesson and the guide pack of its drawing subject.
  A teacher's saved presentation is NOT exposed to parents (it belongs to a class session); this is a stated choice.
- The app's slide screen draws every block type. No editing.

### D. Web

Block renderer shared by the preview and the presenter; editor with layout select, block edit, notes; panel
"Dựng từ hướng dẫn vẽ".

## 4. Acceptance

1. A slide without the new fields reads and saves as before.
2. Invalid layout, block type or oversize block is refused with a field error.
3. Building from a pack returns the slides above for all 15 subjects, with credits on every clip and photo.
4. A teacher can build, edit, reorder, present, save and mark ready; notes show only to the teacher.
5. The Parent app opens a lesson as slides with the same blocks, with no edit control.
6. Backend tests, web tests, mobile tests pass; repository security validator passes.

## 5. Not in scope

Voice playback inside slides, a school template library, and sharing a teacher's saved presentation with parents.
