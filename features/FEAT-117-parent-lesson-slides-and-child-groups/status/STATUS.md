# FEAT-117 status

- 2026-12-08: plan revision 1 APPROVED. Code done in the working tree; nothing committed, pushed or deployed.

## Done

- Backend:
  - Table `be1_parent_group_member_children`, created by migration `20261208_pgc_0001`. It extends head
    `20261204_sv_0002`; the test pinning that head was updated to name the new leaf.
  - New route `PUT /api/lesson-library/v1/me/parent-group-memberships/{membership_id}/children`.
  - Membership lists and invitation lists carry an optional `child_profile_ids`.
  - OpenAPI catalog entry added.
- App:
  - `LessonSlidesScreen` lays out the lesson in this order: overview, each drawing step, conversation hints,
    story direction, then activities.
  - On the drawing steps, the strokes come from `POST /api/parent/v1/ai/sketch-guides` with the lesson topic and
    drawing subject. That route uses the catalog or a recipe and makes no Modal call.
  - The library has a "Xem dạng slide" button.
- "Theo bài giảng" path:
  - Picking a lesson sets the topic, the drawing subject and the idea, then opens the idea screen. The topic and
    subject screens are skipped.
  - The old drawing-guide step now shows the lesson slides.
  - Back from the idea screen goes to the lesson list.
- Groups per child:
  - A child switch on the groups screen.
  - "Nhóm này dành cho bé nào?" when accepting an invitation; with one child, that child is chosen.
  - A "Dành cho bé" editor in the group detail.
  - A "Nhóm phụ huynh" row on the child page.
  - A group not linked to any child shows for every child and is marked "Chưa gắn với bé nào".
  - Joining comes first and saving the children second, so a server without the new route still lets the parent join.

## Checks

- Mobile:
  - tsc is clean.
  - vitest: 46 files and 450 tests pass, including the new `parentLessonSlidesAndGroups.test.ts`.
  - The UI copy check passes.
- Backend:
  - `test_lesson_library_parent_group_identity.py` passes (18 tests, including new ones for setting children and for
    refusing another parent's membership or child).
  - The selected lesson-library, parent-group and migration tests leave the same 9 failures as a clean HEAD
    worktree, so none is new.
  - The OpenAPI and app-composition tests leave the same 3 failures as clean HEAD. One of them, the baseline route
    surface test, also lacks the FEAT-115 route.
- `tools/validate_repository_security.py` passes.
- The migration's DDL was compiled for PostgreSQL. It was not applied to a real database, because the offline render
  in `env.py` already fails on HEAD.

## Not done

- Emulator check of the new build. The rebuilt release APK was installed on emulator-5554 with `install -r`.
  The install signed the app out, so the check is waiting for the parent to sign in again.
- Staging backend deploy. Until the backend is deployed, staging has no children route, so groups show for every
  child and the child choice is not saved.

## Plan revision 2 (2026-12-08)

- D, done in code:
  - Library "Dùng bài học này" calls `startSessionWithLesson`, which runs the same checks as "Bắt đầu" and opens the
    idea step with the lesson.
  - With no child selected, the lesson waits and starts once a child is chosen.
  - The button is no longer disabled in the library.
  - The type check (`tsconfig.typecheck.json`) is clean, and vitest passes 46 files and 451 tests.
- E, done in code:
  - The owner allowed the install. `@react-native-google-signin/google-signin@13.3.1` was added, and the lockfile
    gained 24 lines.
  - `GoogleSignInButton` uses the native account chooser with the Firebase web client ID. The ID token still goes to
    Firebase `accounts:signInWithIdp`. Cancel and "sign-in in progress" errors stay silent; other errors show a safe
    Vietnamese message, and the error code is logged as `parent_google_sign_in_failed`.
  - The client ID lives only in the workspace root `.env` (the ignored `.env` beside `pnpm-workspace.yaml` in the main checkout), as the owner asked.
    The staging-test build reads it from there through the process environment. Nothing was added to `.env.mobile`,
    and `google-services.json` is not used or copied.
  - The owner registered the SHA-1 in Firebase. Their downloaded `google-services.json` lists app
    `com.sketch2life.parentexpo.dev` but only a web OAuth client (type 3), so the emulator check shows whether Google
    accepts the Android app.
  - Type check clean, vitest 46 files and 451 tests, UI copy check valid, security validator passes.
- Running `pnpm typecheck` with pnpm v11 rewrote `pnpm-lock.yaml`, because pnpm runs an install before scripts. The
  lockfile was restored with `git checkout`. Use `npx tsc --noEmit -p tsconfig.typecheck.json` instead.
- Emulator, 2026-12-08 19:49, release APK rebuilt and installed:
  - The auth screen enables "Tiếp tục với Google"; the "chưa được cấu hình" warning is gone
    (`evidence/emulator_rev2/01_auth_google_enabled.webp`).
  - Tapping it opens Android's native Google sign-in. The emulator has no Google account, so Android asks to add one
    (`evidence/emulator_rev2/02_google_native_account_flow.webp`).
  - Not yet verified: whether Google accepts the app's SHA-1 after an account is chosen (DEVELOPER_ERROR would show
    the safe message and log `parent_google_sign_in_failed` with code 10), and the library "Dùng bài học này" path.
    Both wait for the owner to sign in on the emulator; the agent does not enter passwords.

## Renumbered

- 2026-12-08: renumbered from FEAT-116 to FEAT-117 before the first push. Another workstream had already pushed
  `features/FEAT-116-parent-share-exact-age` to `deploy/staging-cloud`.
- Rebased onto `origin/deploy/staging-cloud` (ecd48f83). After the rebase, the OpenAPI catalog test failed: the other
  workstream's a7563513 had made it green and pinned the operation and path counts. The counts now include the
  FEAT-117 PUT, and its catalog entry declares the `application/json (required)` body.
  `test_openapi_contract_catalog.py`, `test_lesson_library_parent_group_identity.py` and
  `test_svg_catalog_review_routes.py` all pass (70 tests). Mobile: type check clean, vitest 453 tests, UI copy check
  valid.
