# FEAT-113 amendment 7: close-up pictures from the image model, rings that match the child's popup (2026-12-16)

Owner words (translated): "These are the pictures Gemini made: check the quality and use them for the popup; fix the preview so a
teacher sees what the child sees; and the circles could have different colours, and when one part has been told its circle goes
out; can a teacher customise that? Research and try."

## Design calls (mine, for the owner to correct)

1. **Pictures.** 100 step pictures (one per step of the fifteen subjects; file `<subject>_<NN>.png` is step NN) are shipped as
   `backend/src/sketch2life/resources/guide_gemini/<subject>_<NN>.jpg` (640 px, quality 74), served as `gem_<subject>_<NN>` by the
   existing guide-photo route. The 25 "action" pictures stay with the owner and are not used yet.
2. **Popup.** A step shows its own close-up with no zoom and no ring. A teacher may still circle parts on it.
3. **Rings (shared rules, web preview = child popup).** Before the voice: every ring, numbered. During the tour: only the ring of the
   part being told, and the picture looks at it. After a part is told its ring goes out; when all are told none shows.
4. **Colour.** Six colours (orange, blue, green, pink, purple, red). A ring without a chosen colour takes the colour of its part's
   place in the order; parts sharing a label share colour. Contract field `color` on a mark (optional).
5. **Teacher.** Colour swatches next to the ring name and text; the order of telling is the order of the rings (arrows already there).

## Not covered

Android rebuild of the child app (code is changed and type-checked, not run on a phone), voice for new sentences, the 25 action
pictures, commit, push, merge.
