# Rev4 — Media and activity repair

Frontend and backend source changes applied 2026-12-26. Immediate draft media uses the uploaded file locally; saved media uses opaque occurrence-scoped upload references. Added MP4-only upload purpose (20 MiB), validation, draft canvas video refs and playback endpoint. Added editable questions/vocabulary and sizing control for previously narrow video widgets. This is a local owner-requested extension, not a signed SRS amendment. Verification pending.

## Verification
- Targeted frontend suite (Vitest runner config, cache disabled): 10 files / 141 tests passed, including immediate draft image regression and editable activity control.
- Backend: AST parse of 28 Python files and pure MP4 schema, domain persistence, purpose and signature smoke passed.
- TypeScript initial check: four pre-existing diagnostics in teacherHttp.ts and shared guide components; no diagnostics from changed T02 files.
- Browser route reached teacher login; authenticated occurrence E2E is pending.

- Final frontend: 141 targeted tests plus 73 page/serialization tests, all 214 passing. Final TypeScript check retains exactly the four unrelated baseline diagnostics.
- Local API: runtime route/policy smoke passed; Alembic upgraded 20261208_sh_0002 to 20261226_pv_0001; restarted API and browser GET http://127.0.0.1:58100/health returned status ok.
- Authenticated browser E2E blocked by teacher login. No occurrence contents modified during testing.

## Authenticated browser E2E (2026-12-26)
- Occurrence ca347066-6f05-4fea-b5a4-9e36812e86a1: initial saved lesson seven slides. Created temporary free slide.
- Synthetic 480x270 PNG upload showed Đã thêm and image rendered on canvas before save; selected image, moved it independently.
- Project-generated benchmark MP4 uploaded from local disk; rendered preview; 16:9 sizing and independent dragging worked.
- Created custom question/answer, resized and dragged widget. Saved draft; reload preserved image, video and question. Presenter played saved MP4 (duration 10 s, original 1280x720, paused=false; screenshot at 3 s) and revealed custom answer.
- Imported fish vocabulary from library and changed first term and explanation; canvas updated immediately.
- Removed only temporary slide, saved cleanup revision, reloaded; seven original slides in original order and Đã lưu. Earlier temporary draft remains in revision history by design.
- Authenticated E2E passed; credentials were not recorded.
