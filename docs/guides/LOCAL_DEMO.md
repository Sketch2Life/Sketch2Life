# Local demo data

`docker compose up` can load synthetic demo data (organisations, classes, 27 logins, 15 lesson
packs) into a fresh local database. It uses the settings in `.env`, including your Firebase
project: the demo logins are created there, so use a development project, never the deployed one.

Add the variable `S2L_DEMO_PASSWORD` to `.env` with your own password (at least six characters),
then start the stack:

```powershell
docker compose up -d --build
```

All demo logins share that password, for example `admin@sketch2life.com.test` (platform admin) and
`nam.le@sketch2life.com.test` (parent). The other addresses are in `backend/tools/seed/data.py`.

## It runs once

A database that already holds demo rows is left alone, and data made in the app does not trigger a
new run. Without `S2L_DEMO_PASSWORD` the stack starts with no demo data. Existing Firebase accounts
are never changed; an account that has another password stops the lesson step.

Check what happened:

```powershell
docker compose logs local-seed local-seed-lessons
```

A run that stopped part-way needs a reset, because stages commit separately. The next command
**deletes the local database and files**:

```powershell
docker compose down -v
```

The lesson packs' review files are still drafts; the seed publishes them in the local database only.
The seed cannot reproduce real AI or video generation, real payments, previous object-store assets
or real users. Sessions, invitations and monthly credits expire under the product rules.

## Story videos on a local machine

The video worker is off by default (`docker compose --profile video up -d video-worker`) and
spends Modal, Gemini and VieNeu credit. It reads the repo-root `.env`. A story video redraws the
drawn subject with Gemini and never shows the raw drawing instead, so the worker needs all of:

- `GEMINI_API_KEY`
- `SKETCH2LIFE_GEMINI_DRAWING_REDRAW=true`
- `SKETCH2LIFE_GEMINI_SYNTHETIC_DATA=true` (synthetic drawings only: the drawing is sent to Gemini)
- the Modal and VieNeu settings listed in `.env.example`

When one is missing the worker logs `video_redraw_unavailable` at start and every video fails
with `VIDEO_DRAWING_SHEET_UNAVAILABLE`. A subject whose redraw Gemini does not give, or the engine
does not accept, fails with the same code. `SKETCH2LIFE_STORY_PIPELINE=true` is only needed for
painted scene backgrounds and props; without it the library pictures are used.
With `SKETCH2LIFE_STORY_VIDEO_PICTURE_STORE=true` the scene preview also shows the redrawn
subject (restart `api` too; the first preview is slow and paid) and the video reuses it.
`SKETCH2LIFE_STORY_VIDEO_SAVED_PICTURES` (local and test only) names a folder of saved redraws
that are read before Gemini is asked, and alone when no key is set.
