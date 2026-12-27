# Amendment 10 - rings on the whole drawing, close-up beside it, rings that show

## Why
Owner (translated): "Doesn't the ring go on the original drawing used to teach the strokes? The other pictures are already zoomed.
Something looks wrong - check, redo the whole UI, research and do it." Then: "Pick a colour that stands out, or work it out - an orange ring
on an orange cat. How will anyone see it? Make it stand out."

## Found
Rings were drawn on the Gemini close-up (already zoomed) and the camera zoomed again, with boxes padded from a coarse table.

## Done
- Model: `LearningStep.photo` = whole drawing (`ill_<subject>`) with rings; new `LearningStep.closeup` = close-up, no rings. Old drafts (ring on
  a close-up) keep working as one picture and can be converted with one tap.
- `resources/guide_photos/places.json`: hand-measured boxes of every part (100 steps); composite step names (eyes and nose) get a ring per part.
- Ring colour is chosen from the picture along the ring's edge (`domain/guide_ring.py`, CIELAB distance); parts of one step take different
  colours; a white halo sits under every ring (web `gp-halo`, mobile white stroke).
- Web: lesson player shows close-up large + whole drawing small (tap swaps; during a multi-part tour the whole is large), editor rings the whole
  drawing, tabs (lesson / drawing / voice). Mobile code ported (`closeup`, inset, `PartChips`).

## Not covered
Commit, push, rebuilding or running the phone app.
