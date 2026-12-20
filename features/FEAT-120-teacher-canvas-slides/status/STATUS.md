# FEAT-120 status

- 2026-12-20: plan revision 1 APPROVED (Tasks 1-14, 16). Executing subagent-driven. Task 15 gated.
- 2026-12-21: Task 13 web check done in a real browser (harness, fake APIs): 4 defects fixed (abdbcf52, c4b38dc1, 5b30a272, 0647faf4); open items in evidence/WEB_CHECK.md.
- 2026-12-21: Task 13 review follow-up: transform-end node reset + no drag/resize while saving (558a86e1); selection-bar hint for widgets/video (7f498bc2). Known deviation recorded in PLAN.md 3.1 and IMPLEMENTATION_PLAN.md Global Constraints.
- Open question for the owner (stacking, both platforms): the web draws VIDEO and WIDGET elements above all other elements (HTML overlay above the Konva stage), while the phone draws every element in array order (CanvasSlide.tsx `readableElements`). So a text placed above a video in the editor is hidden under the video on the web but visible on the phone. Options: (1) accept for v1; (2) a z-ordered widget layer on the web; (3) make the phone also draw widgets and video on top, for consistency.
- 2026-12-21: Task 14 (mobile CanvasSlide, 796dad6c) done. Task 16 final suites (run on the branch at 796dad6c):
  - Backend (canvas + block slides unit and contract tests): 59 passed, 0 failed.
  - Web: `npx vitest run` 180 files, 1884 tests passed; 1 known unhandled error (GuideGallery in sampleRunRoute.test.tsx, baseline). `npx tsc --noEmit -p .` clean.
  - Mobile: `npx vitest run tests` 51 files, 495 tests passed. `validate-ui-copy` valid. `tsc` 111 errors (known art-renderer baseline), none in FEAT-120 files.
  - `validate_repository_security.py`: only the untracked `compose.override.yaml` finding (known, never committed).
- Emulator check NOT done: see `evidence/MOBILE_CHECK.md` (no canvas slide reachable before Task 15; no fixture route for slides; no emulator running).
- Not verified: real device rendering and "Xoay ngang"; real Telex/IME; real backend save; web items in `evidence/WEB_CHECK.md`. The :5173 dev server shows a blank page until the owner runs `npx vite --force` in `apps/web`.
- Task 15 (parents see a teacher's presentation) is NOT done and NOT approved. Owner questions: (1) only READY revisions? (2) which parents: the class of the occurrence, or recipients of the shared lesson? (3) do teacher notes stay hidden?
- Deferred minors: `allowFontScaling=false` ignores the system font size; Modal lacks `statusBarTranslucent`; Linking.openURL has no `.catch`; Task 10 gallery focus pull-back from outside the dialog.
- 2026-12-21 final-review fixes: phone text uses line height 1x and is not clipped by its own box; web uses one `CANVAS_FULL_NOTICE`.

## Open items from the final review (not fixed, owner/next task)

- Real-Postgres canvas path never run live. Deploy gate: save a canvas image, serve it via the nested JSONB contains query, and hit an ownership error.
- `shared/slides/slideBlocks.ts` imports from `modules/teacher/canvas/canvasTypes` (inverted layering); move `canvasTypes` to `shared/slides`.
- The API guard rejects the whole presentation if one element fails; mobile filters the bad element instead.
- The server accepts SET_MEDIA on a FREE slide (stores invisible data).
- Canvas text is invisible to screen readers in preview/presenter (drawn on a `<canvas>`); mobile is fine.
- Rail thumbnails mount a Konva Stage each and refetch uploaded images (no cache).
- Phone word-wrap is by word while web wraps by character, so line breaks can differ.
- Task 14 polish, to fix together with Task 15: `Linking.openURL` without `.catch`, Modal lacks `statusBarTranslucent`, `allowFontScaling=false`, negative `stroke_width`.
