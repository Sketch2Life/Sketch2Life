# Amendment 4 — subject photos, lesson panel, local login (2026-12-16)

Scope note: code over SRS. This file records what the development code does after the changes; nothing here is signed off.

## 1. Default subject pictures (21 subjects)
- The default picture of every drawing guide is now a child-friendly photo-style image, not the flat SVG drawing.
  `render_illustration` (backend `infrastructure/svg/guide_illustration.py`) serves `resources/guide_photos/<subject>.jpg`
  when it exists and its step boxes are in `resources/guide_photos/boxes.json`; otherwise it falls back to the drawn picture.
  The `ill_<subject>` ids are unchanged, so teacher guides, parent routes and mobile keep working.
- A teacher or admin can still replace the picture with their own upload (`up_…`), as before.
- `boxes.json` holds one `[x, y, w, h]` (fractions of the picture) per step, placed by hand and checked on an overlay of every
  image. Steps whose part is not visible in the image (for example the basket of the bicycle, the hose of the firefighter,
  the ladle of the chef, the hoe of the farmer) point at the nearest visible detail.
- `GET /api/parent/v1/guide-photo/ill_*.jpg` now answers `Cache-Control: private, no-cache` with an `ETag` (304 when unchanged),
  because the picture can change; uploads keep the one-day cache. The web client fetches media with `cache: "no-cache"`.

## 2. Provenance of the images
- Generator: `evidence/generate_subject_photos.py` (prompt per subject, seeds 11 and up, 1024 px request, centre crop of the top
  92.5 % square to drop the service corner mark, saved as JPEG 710–768 px).
- Service: the free Pollinations image endpoint (`image.pollinations.ai`), called anonymously on 2026-12-16; the underlying model
  is chosen by the service and not recorded in the response. Licence and training-data terms: **not established**. Treat the
  images as placeholders until the owner decides to keep them or replace them with licensed images or teacher uploads.
- Vehicles use a second prompt ("small toy model on a wooden table, whole toy visible") because the first prompt cut vehicles
  at the frame edge. The elephant uses a second, brighter prompt (sunny meadow, baby elephant) because the first image was dark and frontal.
- Rejected on the way: Canva (the owner declined), Modal FLUX (paid credits), local GPU (too small).
- People in the occupation images are synthetic faces; no real child or real person is depicted.

## 3. Lesson-plan illustration panel (teacher "slide giáo án")
- `LessonIllustrationPanel` now suggests and shows the drawing guide that fits the lesson (name found in subject/topic,
  longest name wins) and lets the teacher pick another guide or remove it. The pick is stored as `guide:<subject>` in the existing
  `svg_catalog_entry_id` field (an opaque id), so the lesson contract is unchanged. Old catalogue ids are ignored.
- The Teacher and Admin "Danh mục hình vẽ" pages open on the drawing guides; the old "Hình vẽ" tab is gone. The old list is
  reachable only with `?tab=shapes` (kept for reviewing submissions that already exist).
- Not changed: the slide editor's media kind `SVG_CATALOG` and `SVG_AI` (presentation contract) and the parent/mobile screens
  that still read the old catalogue.

## 4. Local login without time sync
- The token check allowed only 10 s of clock difference, so a drifting Windows or Docker clock made every login fail with
  "Token used too early". `SKETCH2LIFE_FIREBASE_CLOCK_SKEW_SECONDS` (default 10, capped at 60, the most Firebase allows)
  now sets it; the local ignored `.env` sets 60. CORS origins for `localhost:5174` and `127.0.0.1:5174` are set in the same file,
  because the web calls the API at an absolute address and `localhost` versus `127.0.0.1` was a cross-origin call.

## 5. Checks run
- Backend: guide, authoring, custom router, customisation, topic suggestion and token verifier tests pass in the API image.
- Web: `tsc` clean; teacher, platform-admin and shared/guides suites pass. Full web suite not re-run after the last edits.
- Not run: mobile tests on the deploy branch, real Firebase login by a person, admin view at narrow widths.

## 6. Gallery list of guides (Teacher and Admin)
- The guide home is a gallery (`GuideGallery`): one card per subject with its picture, name and step count; the teacher's own guides
  as cards with their status; filters All / Mine (and Waiting for review for an admin) and a search box.
- Hover or keyboard focus on a card fades the picture and draws the subject stroke by stroke (strokes from the new
  `GET /api/guide-custom/v1/subjects/{subject}/lineart`, one list per step in a 0–100 square). Nothing animates when the system asks for
  reduced motion.
- Click on a subject card opens a read-only detail (preview that follows the steps) with "Lưu thành bản của tôi" and "Bắt đầu trống";
  an admin also gets "Soạn bản hệ thống" and a pencil on the card. Click on one of my cards opens the editor; click on a waiting card
  opens the review.
- Checked in a browser against the real guide routes with a fake identity (teacher and admin); not checked with the real login.
