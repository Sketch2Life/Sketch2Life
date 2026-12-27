# FEAT-113 amendment 1 (2026-12-13)

Records what the owner decided after plan Rev 0, and what changed in the design.

## Owner decisions (own words kept in `approvals/TASK_APPROVAL.md`)

- Only the three topics (animals, vehicles, professions) and the fifteen subjects in the picture.
- Make each guide as detailed as possible; give the knowledge a later AI needs to write scripts, like a KB.
- Use the three Montessori books for research.
- Read the knowledge aloud with VieNeu; on the picture, circle or highlight the part being drawn and show a short
  note about what it does.
- The guide is for the existing subjects; the choice of topic and subject is fixed to these.

## Design changes

- Highlight region: a padded rectangle round the step's strokes, or only `highlight_strokes` when set; computed from
  geometry, never hand-typed.
- Callout at most 60 characters; knowledge core 120, more 220, challenge 160; voice clips of at most three clauses of
  at most 100 characters.
- `kb` per subject with common sections and one set per topic; facts cite sources; packs stay `DRAFT` until verified.
- Topic id for vehicles stays `transport` so old history, pictures and drafts keep working.
- Subject cards: a topic now lists all five subjects, so the contract allows three to five cards and the rotation
  runs one batch of the whole list. The "Đổi thẻ" buttons are removed.

## Not changed

- Recipes, `SvgTopicStrokeGuideV1` and the old guide fields. `learning` is optional; older builds ignore it.
