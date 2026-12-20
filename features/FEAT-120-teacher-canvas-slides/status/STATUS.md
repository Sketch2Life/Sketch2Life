# FEAT-120 status

- 2026-12-20: plan revision 1 APPROVED (Tasks 1-14, 16). Executing subagent-driven. Task 15 gated.
- 2026-12-21: Task 13 web check done in a real browser (harness, fake APIs): 4 defects fixed (abdbcf52, c4b38dc1, 5b30a272, 0647faf4); open items in evidence/WEB_CHECK.md.
- 2026-12-21: Task 13 review follow-up: transform-end node reset + no drag/resize while saving (558a86e1); selection-bar hint for widgets/video (7f498bc2). Known deviation recorded in PLAN.md 3.1 and IMPLEMENTATION_PLAN.md Global Constraints.
- Open question for the owner: video and learning-material widgets always draw above text, shapes and pictures (HTML overlays over the Konva stage), unlike "array order is stacking order". Accept this for v1, or follow up with a z-ordered widget layer (interleaving HTML and canvas layers) or a placement restriction (for example widgets cannot overlap other elements)?
- 2026-12-21: Task 14 (mobile CanvasSlide, 796dad6c) done. Task 16 final suites (run on the branch at 796dad6c):
  - Backend (canvas + block slides unit and contract tests): 59 passed, 0 failed.
  - Web: `npx vitest run` 180 files, 1884 tests passed; 1 known unhandled error (GuideGallery in sampleRunRoute.test.tsx, baseline). `npx tsc --noEmit -p .` clean.
  - Mobile: `npx vitest run tests` 51 files, 495 tests passed. `validate-ui-copy` valid. `tsc` 111 errors (known art-renderer baseline), none in FEAT-120 files.
  - `validate_repository_security.py`: only the untracked `compose.override.yaml` finding (known, never committed).
- Emulator check NOT done: see `evidence/MOBILE_CHECK.md` (no canvas slide reachable before Task 15; no fixture route for slides; no emulator running).
- Not verified: real device rendering and "Xoay ngang"; real Telex/IME; real backend save; web items in `evidence/WEB_CHECK.md`. The :5173 dev server shows a blank page until the owner runs `npx vite --force` in `apps/web`.
- Task 15 (parents see a teacher's presentation) is NOT done and NOT approved. Owner questions: (1) only READY revisions? (2) which parents: the class of the occurrence, or recipients of the shared lesson? (3) do teacher notes stay hidden?
- Owner question (stacking): widgets and video always draw above other elements on web (and in phone view when they go through renderWidget). Accept for v1 or build a z-ordered layer?
- Deferred minors: `allowFontScaling=false` ignores the system font size; Modal lacks `statusBarTranslucent`; Linking.openURL has no `.catch`; Task 10 gallery focus pull-back from outside the dialog.
