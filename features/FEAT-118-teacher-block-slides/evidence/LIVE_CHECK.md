# FEAT-118 live check, 2026-12-19

Parent app on the Pixel_10 emulator against the rebuilt local API (Docker), parent demo account.
A temporary public lesson "Cùng vẽ chú mèo" was inserted into the local database for the check and deleted afterwards
(`lesson.library_items` is back to 0 rows). A database dump taken before the check is outside the repository.

- Library list -> lesson detail -> "Xem dạng slide" opens 17 block slides (`mobile/01`..`07`).
- Photo block loads through the guide-photo endpoint; the body ring is drawn (`05`); credit line shows.
- Draw-steps block draws the recipe strokes and steps with "Bước trước/Bước tiếp" (`02`).
- Questions, vocabulary and safety blocks render; no answers or teacher notes are shown to the parent (`03`, `04`, `06`).
- Clip block plays the guide clip after the tap (`07`).

## Found and fixed during the check

- Passing `application.learning.guidePhotoSource` as a bare function lost `this` and crashed the photo block; now wrapped.
- The safety slide repeated the overview sentence inside the longer note; the builder now drops the shorter duplicate
  (test `test_a_safety_slide_does_not_repeat_the_overview_sentence`).
- The draw-steps canvas pushed its buttons under the footer; the canvas is now a fixed 300 high.

## Not checked live

- The Teacher slides page (builder panel, block editing, notes, presenting): the local database has no classroom or
  lesson occurrence to open it with. It is covered by 689 web tests and the route contract tests only.

## Teacher slides page (web) - checked in the browser, 2026-12-19

The teacher sign-in is real Firebase, so the page could not be opened as a teacher. A temporary harness page
(deleted afterwards, not committed) mounted the real `TeacherSlidesPage` with the occurrence, plan and presentation
APIs faked, and the guide-slide set taken from the real backend builder (`slide_set("cat", "3_4")`).

Checked in the page:
- "Dựng từ hướng dẫn vẽ" with the cat subject adds 15 slides to the draft ("Đã thêm 15 slide về mèo").
- The editor shows each slide with its layout and its blocks (photo with caption/credit, text, bullets, notes), each with move and delete buttons.
- Save sends 15 ADD_SLIDE operations carrying layout, blocks and notes; sent in reverse so the final order is right
  (title, observe, parts, draw, questions, vocab, safety, review).
- After saving, the preview showed 16 slides: the photo slide with the ring on the body part and its chip, the draw-steps slide
  ("Bước 1 / 8" to "Bước 2 / 8" with Next), and the questions slide with the teacher's note.
- Not covered: real sign-in, the real save call to the server, "Trình chiếu" (presentation mode), clips (fake video URL refused).

## Teacher slides page - checked with a real teacher sign-in, 2026-12-19

Signed in as the local teacher in the browser pane; a temporary class `seed118-class`, occurrence `seed118-occ`
and approved plan were inserted into the local database (triggers bypassed with `session_replication_role = replica`;
the occurrence's teacher ref must be the account id, not the Firebase subject).
- Create from plan activities: 201. Subject list and guide-slides (cat, 3-4): 200, 15 slides added.
- Save draft: 201, 16 slides, version 2. Mark ready: worked.
- Preview and "Trình chiếu": the real cat photo with the ring on the body part, text and bullets; clip button loads a 7.96 s video.
- Not checked: drawing steps and the rest of the layouts in presentation mode; the teacher page on a phone-sized screen.

## Slide look redesign (web), 2026-12-19

`apps/web/src/shared/slides/slide-blocks.css` rewritten (+ small markup changes in `SlideBlocksView.tsx`): one accent hue per layout,
colours borrowed from the slide canvas so light and dark themes both read, text scales with the presenter canvas (cqi),
numbered question cards, flash-card vocabulary, graph-paper drawing canvas with step dots, framed photos, pill buttons.
Checked in presentation mode on the real page (dark and light): title, observe, photo, draw steps, questions, vocabulary, safety.
Tests: slides + TeacherSlidesPage 41 passed. The Parent mobile slides (`BlockSlide.tsx`) were not restyled.

## Slides follow the current guide, 2026-12-19

The first build drew the old recipe strokes (8 steps for the cat) and ignored a teacher's published layer.
`guide_slides.py` now uses the same order as the Parent guide: the published drawing layer, else the picture split into steps
(`resources/guide_drawings/auto_steps.json`, 10 steps for the cat), else the recipe; and `build_learning` gets the published
customisation (texts, photos). Checked live: the new slide shows "Bước 5 / 10" with the traced cat. Backend tests: 23 passed.
A step without text (the automatic split has none) shows only "Bước n / m" and the dots.

## Round 4: answers, no source line, no scroll, mobile restyle

- Question slides now carry an answer for every item (`resources/guide_packs/question_answers.json` for the age questions, the step answers for the rest); a unit test covers every subject and both age groups.
- Photo and clip source lines are no longer shown on web or mobile (the credit stays in the stored data).
- Presenter canvas no longer scrolls: `useFitToCanvas` shrinks the whole slide until it fits. Stepped through all 45 slides of the seed deck on the real page: no overflow (the 6-question slide needs scale 0.69).
- Mobile `BlockSlide` restyled: per-layout accent, title bar, step dots, tap-to-reveal answers, flash-card vocabulary, warm safety card. Not yet seen on a device.
- A presentation saved before the drawing-guide fix keeps its old 8-step draw slide until the teacher adds the guide slides again.
