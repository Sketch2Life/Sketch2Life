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
