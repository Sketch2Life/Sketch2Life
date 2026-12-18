# Amendment 15 (draft, 2026-12-17): new subjects, topics, review by school or platform

Owner's words (chat, translated): the "Tạo mới" form should create a drawing guide for a brand-new subject, with a modal that asks name, topic, subject; admin gets CRUD for topics and subjects; a teacher's new subject goes to the school manager if it is for the school and to an admin if it is for the platform; an admin's goes to another admin; the guide must reach parents. Owner also believed that a PNG dropped into "clean" is cut into strokes automatically.

## What was checked (2026-12-17)
- The PNG to clean to strokes step exists only as **offline scripts** (`evidence/prototype_skeleton_cat/clean15.py`, `all15.py`, need scipy and scikit-image), run once for the 15 built-in subjects; the result ships as `resources/guide_drawings/auto_steps.json`. Nothing in the API does it for a new picture.
- The backend has `extract_image_line_art` (whiteboard feature; Pillow and NumPy only, tuned for scene pictures, not for a crayon subject picture).
- Subjects today are fixed: a guide pack per subject (`guide_packs/vi.<subject>.pack.json`) with a `topic_id`; custom guides are layers over a pack. A new subject has no pack, so the document must carry its own steps.
- The SVG catalog (`/api/svg-catalog`) already has school and platform assets with a review, but it needs an SVG with licence, not a PNG.

## Proposed phases (each ends with tests and a browser check)
1. **Topics and subjects store** (admin CRUD: name, icon, topic, order, archived flag) and a "Chủ đề và chủ thể" tab; the modal "Tạo mới" (name, topic, subject: pick or add).
2. **Picture to strokes** for a new subject: upload a PNG (at most 2 MB), clean it and cut it into strokes in the API (scipy and scikit-image added to the API image, same method as the offline script), then the teacher groups strokes into steps with the existing step editor.
3. **Own steps and texts** for a subject without a pack (the document carries its steps; checks, voice clips and previews work from it).
4. **Review**: school level needs the school manager, platform level needs an admin, an admin's own needs another admin (same rule as lesson plans). Before approval only the author and the people shared with see it.
5. **Parents**: an approved new subject appears in the Parent app guide list and plays like the built-in ones.

## Open decisions
- Where the cutting runs: in the API (recommended) or in a worker like the voice worker.
- A school manager needs a review screen (the Manager portal has none for guides today).

## Progress (2026-12-17)

- Phase 1 done: topics (built-in + admin CRUD, tab-less "Chủ đề" view), new-subject store, modal "Chủ thể mới" (name, topic typed or picked, picture, scope).
- A typed topic is stored as `topic_name` on the subject and only becomes a real topic when the subject is approved (`approve_subject`); a refused subject leaves no topic. A typed name equal to an existing topic reuses it.
- Phase 2 done: `guide_line_art.cut_picture` runs in the API (scipy + scikit-image, extra `guide-line-art`, installed in `backend/Dockerfile`). Checked live: a dog picture became 5 steps in a few seconds.
- Fixed: the web client sent `Content-Type: application/json` with FormData (`teacherHttp.ts`), which made every multipart request fail with 422.
- Phases 3-5 done (2026-12-17): per-step label and instruction text (`PUT /new-subjects/{id}/texts`), submit, approve and reject (`/submit`, `/approve`, `/reject`), review queue (`/new-subjects/review`), school-manager screen `/school/guide-review`, admin "Chờ duyệt" tab, approved subjects served to parents by name in `POST /api/parent/v1/ai/sketch-guides` (`new_subject_guide.py`).
- Rules as built: a school subject is approved by that school's manager or an admin; a platform subject only by an admin; never by its owner (an admin's own needs another admin). Only approved PLATFORM subjects reach parents; approved SCHOOL subjects stay with that school's teachers (my call, to be confirmed). A refused subject creates no topic.
- Voice (added after review): the words a teacher writes are read by the cloud voice. Approval puts the clips (intro, each step's instruction, a short "more" line, closing) in the render queue; the response carries a `learning` block built by `new_subject_guide.learning`. Overview and closing sentences are fixed general templates, not facts about the subject. Built-in guides keep their recorded clips.
- Limits: a new subject has no close-ups or knowledge text beyond what the teacher wrote; parents match it by the name they type, the topic picker in the phone app is unchanged; `reference_source.license_uri` is a placeholder https address (the contract requires one).
- Was not built yet (now done): phase 3 (step texts and checks for subjects without a pack), phase 4 (submit/approve/reject endpoints and the school-manager screen; `approve_subject` exists in the store), phase 5 (Parent app list).

## Amendment 16: sharing with parents (2026-12-17)

- New sharing level `PARENTS` ("Phụ huynh (admin duyệt)") in "Ai xem được". Choosing it sends the guide to review with `for_parents: true`; another admin approves (never the author). Approval keeps the guide as one more guide of the subject and does NOT replace the system guide (that is still "Gửi duyệt").
- Parent API (read only): `GET /api/parent/v1/guide-library` lists approved parent-shared guides and approved platform new subjects; `GET /api/parent/v1/guide-library/{guide|subject}/{id}` returns the same draft shape as `sketch-guides` (with the teacher's words as `learning`; a new subject's words are read by the cloud voice).
- Parent app: on "Ý tưởng buổi vẽ", turning on "Gợi ý nét vẽ" shows "Hướng dẫn thầy cô chia sẻ"; tapping one opens it in the existing guide screen.
- Not done: parents cannot author or share guides (the Parent app has no authoring); no per-class sharing to parents.
- Evidence: backend router tests 20 pass, web guide tests 54 pass; mobile typecheck and unit tests could not run in this worktree (toolchain not installed); the APK bundle is the compile check.

## Amendment 17: the Parent topic picker draws from the system's guides (2026-12-18)

- Bug: the Parent app showed "Chưa thể hoàn tất thao tác" after a topic was chosen. Cause: the API returned all seven subjects of a topic while the app accepted three to five and refused the set. The API and the app now agree, and the API returns three.
- `GET /api/parent/v1/topics/suggestions` returns three topics picked at random from the pool: the three curated topics plus every topic an admin created on approval. The same request id gives the same three; a new request gives new ones. The set id is new for every request, so a refresh is never refused as a repeat.
- `GET /api/parent/v1/topics/{id}/drawing-subject-suggestions` returns three subjects picked at random from the curated subjects of the topic plus the subjects admins approved for the whole platform; subjects already shown are left out while enough remain. A school's own subject and an unapproved one never appear.
- Ids made from the guide store (`t_…`, `u_…`) reach the app with `_` written as `-`, as the contract requires.
- The database rotation rows (`parent.topic_rotation_*`) are no longer read by these two routes; the tables stay.
- The app accepts three to seven subject cards and says what went wrong for the two suggestion errors.
- Tests: `test_parent_random_guides.py` and the existing topic, catalog, resolution and guide router tests pass.
- Emulator check (2026-12-18, local API, Metro dev client): sign-in, child profile, three random topics, three random subjects of Phương tiện, then the "Vẽ tàu hỏa" guide (6 steps) opened. Not checked: voice playback, an admin-approved subject, the shared-guides list.
- Local note: a new Firebase parent account needs `SKETCH2LIFE_PARENT_SELF_REGISTRATION_ENABLED=true` in the ignored `.env` (the code allows it only in `local` and `test`); with the default `false` the app shows "Chưa thể đồng bộ tài khoản với máy chủ" (403 on `/api/auth/v1/me` and `/registrations/complete`).
- The Parent app debug build is a development client and needs Metro (`node scripts/android-dev.mjs`); it does not run from the embedded bundle alone.
- Clips for teammates: the 52 short clips (26 MB, Wikimedia Commons, CC BY-SA 4.0, credited in `guide_packs/_videos.json`) now ship in `backend/src/sketch2life/resources/guide_video/`. `GET /api/parent/v1/guide-video/{id}.webm` reads `SKETCH2LIFE_GUIDE_VIDEO_DIR` first and then this folder, so a fresh clone shows the clips with no setup. The recorded voice (about 300 MB of wav) is still outside the repository; see the voice note above.
- Parent picker offers only voiced subjects (amendment 17 follow-up): the curated catalog still listed the six subjects parked in amendment 5 (rabbit, duck, bus, truck, astronaut, farmer), so Parent sometimes drew one and got the plain old guide (strokes only: no photos, clips or voice). `_all_topics()` now drops curated subjects without a pack in `guide_packs/` (15 of 21 stay; 5 per topic). Subjects an admin approves are unaffected. To offer a parked subject again, move its pack out of `guide_packs/_parked/`; the picker follows by itself. Checked in the API container (pool 15 of 15 voiced) and on the emulator: the animals card showed Con gà, Chú chó, Cá nhỏ, and "Vẽ chú chó" opened the voiced lesson card (step 1/7, play, sound).
