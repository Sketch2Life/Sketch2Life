# FEAT-113 amendment 6: drawing-step editor in the gallery (2026-12-16)

Owner words (translated): "Put it into the gallery" (the teacher tool that splits a picture's strokes into drawing steps).

## Design calls (mine, for the owner to correct)

1. **Data.** A guide document may carry an optional `drawing`: `{steps: [{part, text, strokes: [[[x,y],...]]}]}`, coordinates in the
   0-100 square, at most 80 points per stroke, 8-14 steps, at most 40 strokes per step. It is a layer like the text layer: the
   built-in recipe is never edited, a guide without `drawing` falls back to the built-in strokes.
2. **Seed.** The no-AI draft (15 subjects x 10 steps, `evidence/prototype_skeleton_cat`) ships as
   `resources/guide_drawings/auto_steps.json`; `GET /subjects/{id}/drawing-draft` serves it to authors.
3. **Rules.** Saving validates shape and limits (domain `guide_drawing`); sending/approving also needs at least 8 steps and no empty step.
4. **Editor.** A "Chia bước vẽ" panel in the workbench (select/move/delete/merge strokes, name and one short sentence per step, play).
5. Same roles and review flow as amendment 3; storage stays the directory store.

## Not covered

Voice for the new sentences, the mobile child app reading `drawing` (follow-up, needs Android rebuild), commit, push, merge, DB migration.
