# SRS amendment draft for FEAT-101 (not applied, not signed)

For `FEAT-063.../SKETCH2LIFE_SYSTEM_ARCHITECTURE_SRS.md` (v2.7-draft, unsigned). The SRS file is not edited. It adds
to the FEAT-099 draft (`../../FEAT-099-video-motion-and-guide-level/plan/SRS_AMENDMENT_DRAFT.md`), which allows a video
composited from the child's own picture. Until the owner accepts both, `ltx` stays the default and the pipeline stays
switched off.

| Place | Today | Proposed |
|---|---|---|
| FR-AI-04 | storyboard of 5 to 15 scenes, 30 to 90 s | Unchanged length. Each scene also carries the facts told, an English background, up to three props and the renderer stage, all in checked fields. |
| FR-AI-05, FR-AI-13, BR-45 | image-to-video per scene from one drawing | With `layers` and the pipeline: backgrounds and props are painted by an image model from checked words; the child's drawing is moved from its own pixels and is not repainted. |
| FR-AI-06 | decode and character consistency per scene; two retries | Adds: every painted picture is looked at before use (person, animal, text, match with the request, unfit content); two repaints; then a picture drawn by code. |
| BR-36, FR-AI-12, AC-21 | safety policy before script display | Adds: a separate model request reviews each scene before display; an unsafe scene that stays stops the story; remaining doubts are shown to the adult. |
| BR-45 | the adult approves the script | The approval screen also shows the source page of each looked-up point, how far the points were checked and the AI doubts per scene. |
| New | — | Knowledge may be looked up in an external encyclopedia. Only the subject name is sent. Each used sentence keeps its quote and page link. Without a source the video says only what the confirmed drawing shows. |
| New | — | AI-made knowledge cards are kept for reuse with the checks they passed and can be withdrawn. Painted pictures and voice are kept at most two hours. |
| BR-21 (data to models) | confirmed story inputs | The image model receives only the checked English scene words; no drawing, name or profile text. |
| AT / AC | — | The measures of Plan Rev 2 section 9 (wrong facts, review hit rate, unfit pictures 0, waits) become acceptance only after they are measured. |

## Open before signing

- The painting model's licence terms (owner's revenue confirmation for FLUX 3 klein, or the Apache 2.0 model).
- The video screen's AI notice for pictures and text.
- Legal view on sending a subject name to an outside encyclopedia.
