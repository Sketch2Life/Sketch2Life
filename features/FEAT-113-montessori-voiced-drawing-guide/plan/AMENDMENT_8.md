# FEAT-113 amendment 8: two previews, and lessons that say what things do (2026-12-17)

Owner words (translated): "What about the drawing strokes I gave you, can the child see them? I said put them in the popup, why did
you put them into the original picture? Does the step-by-step drawing have no preview? Rework the UI: two views, the drawing-stroke
preview and the popup preview, not only the popup. Also the pictures are in, so polish and improve the lessons of the 15 subjects:
research, find fitting videos, make the guide teach the child many things: animals, how they live and move; vehicles, what they are
for and how they run; jobs, what the people do and how. Research and polish the lessons."

## Design calls (mine, for the owner to correct)

1. **Two previews.** The right side of the guide screen gets a switch: "Pop-up bài học" (what the child sees in the lesson popup,
   as before) and "Nét vẽ từng bước" (the drawing lesson: the crayon picture faded, earlier parts black, the part being drawn red,
   step buttons, a play button). The drawing view follows the teacher's own steps while editing and shows the system's steps otherwise.
2. **Where the close-up pictures go.** They are the picture of each step in the lesson popup (and the picture a teacher rings). The
   crayon picture with drawing strokes stays the cover and the drawing lesson. They are two different things; the switch shows both.
3. **Lesson text.** 40 steps across the 15 subjects are rewritten so each step says what the part does: animals how they move, eat and
   live; vehicles what they carry and how they go; jobs what the person does and how. Limits unchanged (core 120, more 220 characters,
   three clauses a clip). The voice clauses of those steps are rebuilt from the new sentences, so their audio must be re-rendered.
4. **Videos.** Only clips with a recorded licence on Wikimedia Commons; see the evidence note for what was added.

## Not covered

Re-rendering the voice (the local voice model is no longer on this machine; a new download needs the owner's yes), phone build,
commit, push, merge. All packs stay DRAFT: the new facts are author text that a qualified reviewer still has to check.
