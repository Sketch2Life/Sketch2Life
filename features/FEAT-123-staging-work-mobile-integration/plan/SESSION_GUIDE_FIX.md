# FEAT-123 — Session drawing guide subject correction

Revision 1, 2026-12-29. Correct the drawing guide opened from the Parent topic session in the deploy worktree serving the Pixel 10 emulator. Product reference is FEAT-063 v2.7-draft §6.2.1, FR-P-11 and AC-44. No requirement changes.

1. Reproduce the guide showing the earlier selection after an adult edits the drawing idea within the session.
2. Use the current idea for guide lookup when present, and the selected subject when the idea is blank. Keep lesson and learning-path lookups on their own existing sources.
3. Run the targeted mobile tests and reopen the guide on the emulator after changing the idea. Check the title, first step and access to the next step. Check the original selected subject still works with the idea left unchanged.

Acceptance requires the guide to match the requested subject in the same session, with the usual optional guide and capture flow.

## Revision 2 — match the current drawing in the gallery

The owner reports the old drawing still appears and requests a fix without Computer Use. The Parent SVG builder uses old recipe geometry even when the gallery and lesson slides use published drawing geometry or the bundled illustration strokes. Wire those same sources into the session guide, retaining the existing source priority for approved new authored subjects, and retain the established fallback when no newer source exists. Leave unpublished author drafts out of the lookup. Keep the session within the canonical SRS limit of 4–8 stages by grouping consecutive source stages without dropping strokes, and keep educational cards available without presenting their recipe labels as labels for unrelated new drawing stages.

Acceptance: the active local API returns the gallery's geometry and a traceable source for configured subjects. Test the bundled and published paths, the legacy fallback and access to educational content. Reload the API and Android dev client as needed. Use ADB only for emulator inspection and interaction.

## Revision 3 — remove stroke numbers

Remove the numbers drawn over the strokes in the attached Parent guide screenshot. Keep the directional arrows, a small starting dot and the guide's step indicator. Apply the change to the existing mobile SVG renderer and verify the marker geometry and guide render tests. This changes presentation code without adding any visual assets.

## Revision 4 — show strokes only

Remove all directional arrowheads and start dots from inside the drawing canvas. Render the current paths as highlighted strokes, preserve the drawing animation and replay, and leave step navigation outside the canvas. Check the shared mobile renderer in both worktrees with the guide suites. Computer Use is out of scope.

## Revision 5 — show knowledge alongside the drawing

Show each learning item's title and explanation beside the current drawing step. Remove separate learning navigation. Use the drawing step to distribute the lesson items in order, including guides whose counts differ. This is a presentation sequence and does not infer that a specific illustration stroke depicts the learning item's named part. Tap the inline item to open the existing detail modal. Changing drawing steps updates the inline items without opening a modal. Verify matching and differing step counts and test this interaction on the deploy app via ADB where available.

## Revision 6 — open the detail popup on the next drawing step

Keep the short explanation beside the drawing. Tapping Bước tiếp advances the drawing and opens the first learning item for the destination step, when available. Opening the initial guide and going back preserve direct access to the drawing. Restyle the inline card and the detail popup with existing app tokens. Verify next-step behavior, dismissal and manual opening on the dev app.
