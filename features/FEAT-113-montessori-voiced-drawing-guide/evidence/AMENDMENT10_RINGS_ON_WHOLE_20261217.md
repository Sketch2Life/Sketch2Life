# Amendment 10 evidence (2026-12-17)

- Backend tests: packs, places (5 new), authoring, customization, gemini, drawing, voice - all pass.
- Web: `tsc --noEmit` clean; vitest `src/shared/guides` 44 passed (new `GuideWhere.test.tsx`: inset/swap, legacy single picture, live closeup, convert, editor).
- Browser (teacher, 1280x800): cat step 2 shows blue/purple/green rings with white halo on the orange cat, big close-up with "Hình gốc" inset; head step tour chips.
- Mobile: type-checked with the main checkout's type definitions only; not built, not run on a device. Old installed phones show whole picture + rings without close-up until rebuilt.
- Caveats: boxes measured by eye; colours picked by contrast, not by a child's eye; other 14 subjects not all viewed; doctor/teacher clips absent; packs DRAFT.
- `resources/guide_photos/boxes.json` is now unused.
