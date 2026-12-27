# Task approval

- Status: APPROVED for phases 0 to 4 and the voice phase 5, scope below. Not approved: wave 2, commit, push, merge.
- Plan revision: Rev 1 = `plan/PLAN.md` + `plan/AMENDMENT_1.md` (2026-12-13)
- Approver: project owner, in chat, 2026-12-13.
- Owner words (translated): "Only the 3 topics and the 15 subjects in the picture. Make it as detailed as you can,
  research carefully, give knowledge that an AI can later use to write scripts, like a knowledge base. Use the 3 PDF
  books to research. Use VieNeu and read the knowledge aloud. In the drawing steps, circle or highlight the region
  on the picture, show the knowledge or a small text such as what they do. This is for the subjects we already
  have. Fix the topic and subject selection: only the 3 topics and those subjects."
- Approved scope: 15 subjects (animals: cat, dog, chicken, fish, elephant; vehicles: car, bicycle, boat, train,
  airplane; professions: doctor, teacher, chef, firefighter, police officer); knowledge base per subject; highlight
  and callout per drawing step; VieNeu voice for the knowledge; selection limited to the 3 topics and these subjects.
- Answers to plan section 9 (taken from the message): 1 yes, the 15 in the picture; 2 the owner's three books plus the
  two registered references; 3 VieNeu; 4 voice reads the knowledge (autoplay on open, off switch kept); 5 selection
  limited to the available subjects.
- Not covered: wave 2, a Modal GPU batch if the local engine cannot render (will be asked first), commit, push, merge.

## Amendment 2 (2026-12-15)

- Approver: project owner, in chat. Owner words (translated): "Check the audio again, a few are buzzy. Also work out how
  a teacher can customise these SVG guides: edit the popup, add photos, link videos, where to circle, when to zoom.
  Otherwise it is hard-coded. Research and build it."
- Approved scope: `plan/AMENDMENT_2.md` sections A and B. Not covered: commit, push, merge, DB migration, approval of
  any asset into `assets/approved/`.

## Amendment 3 (2026-12-16)

- Approver: project owner, in chat. Owner words (translated): "Needs a review screen; the photo upload needs no source, the
  teacher's own photo; fix the picture; admin can create these, always under the rules, with a review screen; turn all
  pictures into 2D; admin can adjust them; a teacher can make their own or edit the system's and save it as theirs;
  research and try it; when done, tell me whether this must go to the database, whether the database must be redone,
  whether the new SVG must go to S3; test everything properly."
- Approved scope: `plan/AMENDMENT_3.md`. Not covered: commit, push, merge, DB migration, paid GPU image generation,
  approval of any asset into `assets/approved/`.

## Amendment 6 (2026-12-16)

- Approver: project owner, in chat. Owner words (translated): "Put it into the gallery."
- Approved scope: `plan/AMENDMENT_6.md`. Not covered: commit, push, merge, DB migration, mobile app change, paid GPU.

## Amendment 7 (2026-12-16)

- Approver: project owner, in chat. Owner words (translated): "These are the pictures Gemini made: check the quality and use them for
  the popup; fix the preview to match what the child sees; different ring colours, switch a ring off once its part is told; make it
  customisable for teachers; research and try."
- Approved scope: `plan/AMENDMENT_7.md`. Provenance of the pictures: made by the owner with an image model outside this repository
  (folder `bo_anh_montessori`, 125 PNG of 1024 px); the owner's chat message approves their use. Not covered: commit, push, merge, phone build.

## Amendment 8 (2026-12-17)

- Approver: project owner, in chat. Owner words (translated): "Rework the UI into two previews, drawing strokes and popup. Polish and improve the
  lessons of the 15 subjects, research and find fitting videos, teach the child what animals do, what vehicles are for and how they run, what
  jobs involve."
- Approved scope: `plan/AMENDMENT_8.md`. Not covered: new voice download and rendering, phone build, commit, push, merge.

## Amendment 9 (2026-12-17)

- Approver: project owner, in chat. Owner words (translated): "Can't it be that when a teacher types text the voice is inserted automatically?
  Let teachers and admins choose the voice too." Engine choice: "VieNeu run by ourselves". Download: "Cho tải" (yes, download) for
  `pnnbao-ump/VieNeu-TTS-v3-Turbo` (onnx_update, voices, tokenizer files, 547 MB), `pnnbao-ump/VieNeu-Codec` (two decoder files, 457 MB) and the pip
  package `vieneu`, into two folders (`tts_models`, `tts_venv`) next to the repository, outside it.
- Approved scope: `plan/AMENDMENT_9.md`. Not covered: container for the worker, commit, push, merge.

## Amendment 10 (2026-12-17)

- Approver: project owner, in chat. Owner words (translated): "Doesn't the ring go on the original drawing? ... check, redo the whole UI, research and do it"; "pick a colour that stands out, or work it out - an orange ring on an orange cat ... make it stand out".
- Approved scope: `plan/AMENDMENT_10.md`. Not covered: commit, push, merge, phone rebuild.

## Amendment 11 (2026-12-17)

- Approver: project owner, in chat. Owner words (translated): "switch to the VieNeu TTS API, I already have the key."
- Approved scope: worker gains a VieNeu Cloud engine (`POST /api/v1/audio/speech`, key from `VIENEU_API_KEY`), six cloud voices added to `guide_voices.json`. Not covered: re-rendering all clips, changing the default voice, commit.

## Amendment 12 (2026-12-17)

- Approver: project owner, in chat. Words (translated): lesson content with VieNeu on CPU, API only for the teacher's voice test, keep the API route for deploy; add reading of "more", challenge answers, per-part listen buttons, male/female voice, live preview.
- Approved scope: `plan/AMENDMENT_12.md`. Not covered: commit, push, phone rebuild.

## Amendment 13 (2026-12-17)

- Approver: project owner, in chat. Words (translated): "do the remaining things, don't commit; add more clips for the child to watch; if the 200 clips already exist, don't look for them again"; then, after the list of 10 files with source and size was shown, "download more, still too few".
- Approved scope: render the ~200 new voice clips with the local CPU worker; download CC BY-SA or public-domain videos from Wikimedia Commons (15 kept, about 12 MB after cutting), cut to 8 seconds, silent, with credit. Not covered: commit, push, phone rebuild.

## Amendment 14 (2026-12-17)

- Approver: project owner, in chat. Words (translated): "bring this to admin too, admin uses the same thing, admin can create new, not only reforge; teachers can create new or take a template; a library where teachers can look and save to use"; answer to "what does the library hold": "all approved guides"; then "remember there is public, for the school, for teachers, private; when an admin puts one up another admin must approve, like the lesson plans, check and do the same".
- Scope: guide visibility PRIVATE / SCHOOL / TEACHERS / PUBLIC; a library of shared guides with a copy-to-mine action; "Tạo mới" in the gallery for teacher and admin; an admin's system draft goes live only after another admin approves; nobody approves their own guide.
- Checked against the lesson library first: only PUBLIC needs a decision there, and the author cannot approve their own request (`decide_access_grant`, 403). Same rule here. SCHOOL and TEACHERS are shared at once, as SCHOOL is there.
- Not covered: commit, push, phone app, picking single people to share with (lesson plans have it; not asked here).
