# Amendment 5 (2026-12-16): fifteen subjects, crayon pictures, deeper profession steps

## 1. Scope
- Only the fifteen subjects of the owner's picture stay listed: cat, dog, chicken, fish, elephant; car, bicycle, boat, train,
  airplane; doctor, teacher, chef, firefighter, police. rabbit, duck, bus, truck, astronaut and farmer are parked (packs, pictures
  and clip entries moved to `_parked/`; nothing deleted; their recipes stay).
- Pictures: the owner's crayon sheet, cut into fifteen squares (768 px, cream paper). Per-step circle/zoom boxes were re-marked by
  eye for every step and checked on overlays.

## 2. Steps that follow the picture
A step may only name a part the picture shows. Removed (recipe and pack): fish gill and scales (picture has stripes: "vảy" became
"sọc"), elephant tusk (the picture has none: that step now draws the eye), car door and road, bicycle basket, boat round windows,
train smoke and rails. Gills and tusks are still told in the "more" text where true.

## 3. Content
- Professions rewritten around what the person does, why people need them and one thing the child can do (wash hands, say where it
  hurts, raise a hand, count buttons, call 114/113/115 through an adult). Neutral wording; "ai cũng có thể làm ..." steps.
- Real sources replace the "subject-facts-draft" marker: every fact has two or more web sources read on 2026-12-16
  (list in `author_packs_wave1.py`). Vietnam emergency numbers 113/114/115 are confirmed by two government pages.
- All packs stay DRAFT: no qualified reviewer has signed them.

## 4. Known gaps
- Voice: any changed text has no recorded clip until the batch render (costs GPU credit; do it once after the texts are approved).
- Profession faces in the owner's sheet look young; the free image service no longer gives crayon-style output, so the sheet
  pictures are used as they are. A replacement sheet needs only new boxes.
- Clips for doctor and teacher: none. Wikimedia Commons offered nothing child-safe in the categories checked.
- Tooling: `author_packs_wave1.py` re-applies the texts; boxes live in `guide_photos/boxes.json`.

## 5. Gallery preview (owner request, same day)
The hover preview no longer draws black line art. The card picture itself (the crayon image) is uncovered stroke by stroke: the recipe
strokes are only a soft brush mask over the image, then the whole picture shows. Checked frame by frame in a static page with the real
pictures and strokes (cat, airplane, firefighter, train); web guide tests and tsc pass. Not yet re-checked inside the logged-in app.

## 6. Real photo per part: not done
Only cat and dog steps still name a real part photo (15 of 100 steps) and those image files are not bundled. The popup shows the crayon
picture zoomed and ringed. A real photo for every part needs about 100 licensed images (Wikimedia Commons) with credit; waiting for the owner's go-ahead to download.

## 7. New drawings and stroke guides (owner request: the pictures were too plain)
All fifteen recipes were redrawn (`evidence/author_recipes_rich.py`, same parts and order as the packs): every step now draws a whole
piece (ears with an inner ear, eyes with pupil and cheek, whiskers, paws, feathers, wheels with hubs, stethoscope, helmet, jets of
water ...) instead of one bare outline. Closed shapes carry a `fill` colour, used by the gallery cover (coloured, thick outline,
drawn stroke by stroke on hover). Rules relaxed for the one level: at most 6 strokes per step and 44 in all (was 3 and 20); the other
checks (connected, in frame, biggest part first, parts equal to the pack) are unchanged. The child's guide still follows the outlines
only. Research: kids' drawing guides start from the big body and head shapes, then limbs, then face details, one step at a time
(kidsartncraft.com, partyintheartroom.com, jerwoodvisualarts.org). Checked on contact sheets of all fifteen; backend recipe, pack,
authoring, customisation tests pass; web tests pass; API image rebuilt. Not yet seen on a phone (needs an Android rebuild).
