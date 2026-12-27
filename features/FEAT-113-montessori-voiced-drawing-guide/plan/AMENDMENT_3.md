# FEAT-113 amendment 3: 2D pictures, review, system and personal guides (2026-12-16)

Owner request (translated): the editor needs a review screen; a teacher's own photo needs no source; fix the picture; admin can
create guides, always under the rules, with a review screen; all pictures become 2D; admin can adjust them; a teacher can make
their own guide, or edit the system's and save it as their own; research and try; at the end say whether anything must go to the
database or S3; test it all properly.

## Design calls (mine, for the owner to correct)

1. **2D pictures come from the drawing recipes.** Each subject's picture is drawn from its own SVG recipe as flat colour shapes with
   an outline (`infrastructure/svg/guide_illustration.py`), served by the existing guide-photo route as `ill_<subject>`. The part of a
   step is shown by the first zoom (its bounding box) and a circle. Nothing is uploaded or stored, so there is no licence or source.
   Not done: AI-painted art (it needs a paid GPU batch; ask first).
2. **Two kinds of guide.** *System guide* (one per subject; what parents see). *My guide* (a teacher's own; private until sent).
3. **Roles.** `platform_admin` edits and publishes the system guide and decides on guides sent for review. `teacher` makes, edits,
   deletes and sends their own. Save-as copies the system guide's layer into a new guide of the teacher.
4. **States.** DRAFT, IN_REVIEW, PUBLISHED (system) / APPROVED (a teacher's, after admin approval), REJECTED (with a reason).
   Approving a teacher guide publishes it as the system guide of its subject (replacing the previous layer).
5. **Rules always apply.** Every save is checked (limits as in amendment 2). Sending or publishing also needs the review checks to have
   no error: short sentences, no links or phone numbers in text, only YouTube/Vimeo clips of 15 s or less, every circle named, a first
   zoom inside the picture, no frightening words. Warnings do not block.
6. **Review screen.** Shows the guide as the child gets it (picture with zoom and circles, text, clips), the list of checks, and the
   actions (send / approve / reject / publish).
7. **Photos by teachers** need only the file. The uploader is recorded; no title, author, licence or source.
8. **Storage stays a directory** (`SKETCH2LIFE_GUIDE_CUSTOM_DIR`) behind the same store functions; the DB question is answered in the report.

## Not in scope

Editing the SVG strokes; creating a new subject; voice for new text; school-manager review; sending a teacher's guide to one class.
