# FEAT-117 — Lesson slides with strokes in the Parent app, and parent groups per child

## 1. Owner's report (2026-12-08, in chat)

1. Parent groups are the same for both child profiles of one account, however often the parent switches.
   The owner confirmed: two child profiles, one account; each child should have its own groups.
2. A lesson in the Parent app must be viewable as slides.
3. Opening a lesson shows no drawing strokes.
4. The "Theo bài giảng" path: no stroke guide, no slides, and it still asks for a topic.

## 2. Root causes found in the code

| # | Cause | Where |
|---|---|---|
| 1 | A group membership belongs to the parent account only (`be1_parent_group_members.parent_principal_ref`). Nothing links it to a child, so every child of the account sees every group. | `infrastructure/lesson_library/tables.py`, `service.py::list_parent_group_memberships` |
| 2 | The Parent lesson detail is text only (`ParentLessonDetailV1`). The gallery shows it as one long card; no slide view exists in the app. | `LessonGalleryScreen.tsx` |
| 3 | The lesson screens never ask for a stroke guide. The guide route `POST /api/parent/v1/ai/sketch-guides` (curated catalog or authored recipe, no Modal call) is called only from the topic path. | `useParentController.ts::createGuide` |
| 4a | Picking a lesson in the picker runs `setLesson(detail); setStep('topic')`, so the topic screen opens. | `useParentController.ts::chooseLesson` |
| 4b | `DrawingGuideScreen` accepts only 4–8 numbered lines; the lesson text uses "Bước N:" inline, so it shows "Hướng dẫn vẽ chưa khả dụng". | `parentFlowV1.ts::parseDrawingGuideSteps` |

## 3. Changes

### A. Lesson slides (mobile)

- New `LessonSlidesScreen`: one slide at a time, with previous / next and a dot row.
  Slides, built only from the lesson's own fields:
  1. title, drawing subject and objectives;
  2. one slide per drawing step; when a stroke guide exists, it shows the strokes up to that step
     (`ProgressiveSvgGuide`);
  3. conversation hints (`subject_learning_notes`) and the story direction, when present;
  4. one slide per activity.
- The stroke guide comes from `POST /api/parent/v1/ai/sketch-guides` with the lesson topic and drawing subject.
  If no guide comes back, the step slides show the step text only, with a short note.
- Steps are split from `drawing_steps_text` by "Bước N:", by numbered lines, or by line; this replaces the strict
  parser on the lesson path.
- Library: the lesson detail gets a "Xem dạng slide" button that opens the slides.

### B. "Theo bài giảng" path (mobile)

- Picking a lesson sets the topic to the lesson topic, the drawing subject and the idea to the lesson's drawing
  subject, and opens the idea screen. The topic and subject screens are skipped.
- The idea screen shows the lesson; its stroke-guide switch is hidden on the lesson path, because the slides carry the strokes.
- "Tiếp tục" opens the lesson slides with strokes, then the capture step, as before.
- Back from the idea screen on the lesson path returns to the lesson list.

### C. Parent groups per child (backend + mobile)

- Migration `20261208_pgc_0001`: table `be1_parent_group_member_children` (membership_id → be1_parent_group_members,
  parent_profile_id UUID, created_at); primary key on both columns.
- `PUT /api/lesson-library/v1/me/parent-group-memberships/{membership_id}/children`, with body
  `{contract: "SetParentGroupChildrenRequestV1", profile_ids: [...]}` (0–20 ids). The route:
  - checks that the membership belongs to the signed-in parent and is INVITED or ACTIVE (otherwise 404);
  - checks that every profile is an ACTIVE child profile owned by the same parent (otherwise 404);
  - replaces the set.
  Repeating the call gives the same result.
- Membership responses (list, invitations, accept) add an optional `child_profile_ids: string[]`. It is optional, so
  older apps keep working.
- App:
  - Accepting an invitation asks which child the group is for. With one child, that child is chosen.
  - The groups screen shows the current child's groups first and offers a child switch.
  - The group detail lets the parent change which children the group is for.
  - The child page shows that child's groups.
  - A group with no child assigned shows for every child, marked "Chưa gắn với bé".

## 4. Acceptance criteria

1. Picking a lesson on "Theo bài giảng" never opens the topic or subject screen.
2. The lesson slides show, in order: overview, every drawing step, the conversation hints, and the activities.
   Step slides show strokes when the guide route answers, and the step text otherwise.
3. In the library, "Xem dạng slide" opens the same slides for the open lesson.
4. With two children A and B, a group assigned to A shows under A and not under B. Switching back and forth keeps
   this. An unassigned group shows for both, marked.
5. The PUT route refuses a membership of another parent, and a child profile of another parent, with 404.
6. The checks pass:
   - mobile: tsc, vitest and the UI copy check;
   - backend: the new unit tests and the OpenAPI catalog tests (the two that were already red stay noted);
   - `python tools/validate_repository_security.py`.

## 5. Not in scope

- No new teacher-side slide data. The slides are a view of the lesson's existing fields, not the teacher's class
  presentation.
- No change to how teachers invite parents.
- No commit, push or deploy without a new instruction.
