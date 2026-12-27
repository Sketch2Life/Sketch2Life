# Amendment 6: drawing-step editor in the gallery (2026-12-16)

- No-AI draft of the 10 steps per subject (15 subjects): `evidence/prototype_skeleton_cat/` (`final6.py`, `vec4.py`, `vec4.json`, sheets `vec4_1..3.png`); standalone teacher tool prototype `evidence/teacher_tool_prototype/`.
- Product code: domain `guide_drawing.py` (limits and review checks), optional `drawing` layer in the guide document, route `GET /api/guide-custom/v1/subjects/{id}/drawing-draft`, seed `resources/guide_drawings/auto_steps.json` (0-100 square, 1 decimal), web `GuideDrawingEditor.tsx` + `guideDrawingLogic.ts` in the workbench.
- Tests: `backend/tests/unit/test_guide_drawing.py` plus the existing guide authoring/router/customisation tests (35 pass; run with `--basetemp` inside the scratchpad because the default Windows temp folder denies access); web `guideDrawingLogic.test.ts`, `GuideDrawingEditor.test.tsx` and the existing guide tests (27 pass), `tsc --noEmit` clean.
- NOT done: the editor was not opened in a real browser against the running API; the child app does not read `drawing` yet (needs an Android rebuild); no voice for new sentences; known weak automatic drafts (police and firefighter faces late, bicycle clutter) are what the editor is for.
- Security validator: only `compose.override.yaml` still reports an absolute Windows path (not part of this change).
