# FEAT-120 mobile check (Task 16)

Date: 2026-12-21. Worktree branch `feature/feat113-on-deploy`, last code commit 796dad6c.

## Emulator check: NOT DONE

No canvas slide could be opened on the emulator, so there are no screenshots.

- The Parent app cannot receive a teacher presentation until Task 15 (gated on the owner's written yes). Without it no lesson in the app carries a CANVAS block.
- The only fixture route in `apps/ui-mobile` is `EXPO_PUBLIC_FEAT081_VISUAL_PREVIEW` (ParentExpoApp `ParentVisualPreviewHarness`). It previews drawing guides, not slides, and turning it on needs a Metro restart with a new env var, which was not allowed (Metro is shared and must keep running).
- A temporary uncommitted harness was judged not simple and reversible enough on a shared Metro and a worktree with tracked native changes, and `adb-device list` showed no running emulator. No new endpoint or database data was added.

## What is covered instead (automated, not the real device)

- `apps/ui-mobile/tests` : 51 files, 495 tests pass, including the CanvasSlide tests from Task 14 (scaled card, widgets via renderWidget, placeholder for teacher images, video tile). The native host is mocked, so rotation of the text/shapes is not asserted.
- `node scripts/validate-ui-copy.mjs` : UI_COPY_AND_RECOVERY_VALID.
- `tsc --noEmit` shows 111 errors, the known art-renderer baseline; none mention canvas or CanvasSlide.

## NOT verified on a device (all still open)

- Scaled card width on real screens; "Xoay ngang" modal (rotated frame fully visible and centred; the Modal has no `statusBarTranslucent`, so the frame may sit off by the status bar height on Android, worst on tablets); "Đóng"; Android system Back closing only the modal.
- Tap targets of scaled widgets; text/shape rotation; placeholder for teacher-uploaded images; video tile.
- Real Telex/IME (web editor), real backend save, and the browser items in `WEB_CHECK.md`.
- A real Parent seeing a teacher presentation (Task 15 not done).

## Known limits

- `allowFontScaling=false` on canvas text: the system font size setting is ignored.
- Modal lacks `statusBarTranslucent` (above).
