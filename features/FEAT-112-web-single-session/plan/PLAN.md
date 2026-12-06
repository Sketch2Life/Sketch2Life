# Feature plan

- Status: APPROVED
- Plan revision: 2
- Implementation status: IN_PROGRESS

## Goal

One live web sign-in per account for Teacher, School Manager and Platform Admin. Signing in on another browser ends the older session, which shows a blocking notice.

## Scope

Backend (`backend/`) and web (`apps/web/`). No SRS change, no mobile, no Parent.

## Steps

### Part A - backend

Revision 2: the session id is a client-generated id sent in header `X-Web-Session-Id`. Enforcement applies only to requests that carry the header, so Parent and mobile (which never send it) are untouched even though their routers also use `get_verified_adult`. Codex terra found that revision 1 (using `auth_time`) affected Parent routes and could not tell two same-second sign-ins apart.

A1. `infrastructure/config/settings.py`: add `web_single_session_enabled: bool = False` following the file's naming and env conventions.
A2. New `infrastructure/identity/web_session_registry.py`, modelled on `platform_admin/email_throttle.py` (sync `redis.Redis`, `socket_connect_timeout=1`, `socket_timeout=1`, hashed key `s2l:websess:<sha256(subject)>`):
   - `claim(subject, session_id)`: `SET` hash fields `sid` and `claimed_at`, TTL 13 h (last writer wins).
   - `check(subject, session_id)`: returns superseded info (with `claimed_at`) when a stored `sid` exists and differs; None otherwise.
   - Fail-open on missing `redis_url` and on `RedisError`, with a warning log that has no uid, email or session id.
   - `session_id` must match `^[A-Za-z0-9_-]{16,64}$`; otherwise ignore the header.
A3. `interfaces/http/be1_runtime.py` `get_verified_adult`: add optional `X-Web-Session-Id` header parameter. After a successful verify, only when the flag is on and the header is valid, run `check` in `asyncio.to_thread`; if superseded raise `HTTPException(401, detail={"code": "SESSION_SUPERSEDED", "message": "...", "claimed_at": "<iso>"})`. No header means no check.
A4. New router `interfaces/http/routers/web_session.py`, prefix `/api/auth/v1/web-session`, mounted next to the other auth routers (`router_composition.py`):
   - `POST /claim` (needs the header): stores the id; returns `{"active": true}`; flag off or Redis unavailable returns `{"active": false}` with 200; missing or invalid header returns 400.
   - `GET /status` (needs the header): returns `{"active": true}`; the dependency rejects a superseded id with 401.
A5. Tests (backend/tests/unit): registry with a fake Redis (follow `test_platform_admin_account_api.py` style), dependency behaviour (superseded, same id, no header, flag off, no Redis, Redis error, Parent route without header unaffected), router happy path. Do not add `auth_time` to `VerifiedPrincipal`.

### Part B - web

B1. New `apps/web/src/shared/auth/webSessionApi.ts`: generate and persist the session id (`crypto.randomUUID()` without dashes; store next to the remember flag: localStorage when remember is ticked, else sessionStorage; clear it on sign-out), `webSessionHeaders()` returning `{ "X-Web-Session-Id": id }` or `{}`, `claimWebSession()` and `fetchWebSessionStatus()`. Claim errors are swallowed (best effort).
B1b. Send `webSessionHeaders()` on every authenticated web request: add it in the shared places that set `Authorization` (`shared/api/backendApi.tsx`, `lessonSharingApi.ts`, `notificationsApi.ts`, `teacherHttp.ts`, `teacherRosterApi.ts`), without changing other behaviour.
B2. After a successful sign-in (`PortalEntryPage.authenticate`, after `signInAndResolveRole`), create a fresh id and call `claimWebSession()` without blocking navigation on failure.
B3. Detection:
   - `SessionLimitGuard.tsx`: while on a portal route and signed in, poll `fetchWebSessionStatus()` every 30 s and on tab focus. A 401 with code `SESSION_SUPERSEDED` triggers the superseded flow.
   - Any API error envelope with code `SESSION_SUPERSEDED` (one shared place, `shared/api/errorEnvelope.ts` or `backendApi.tsx`) dispatches `window` event `s2l-session-superseded`; the guard listens to it.
B4. Superseded flow in the guard: show a blocking `AccessibleDialog`: "Tài khoản vừa được đăng nhập ở nơi khác lúc HH:mm. Bạn đã bị đăng xuất." with one button "Đăng nhập lại". The button runs the same sign-out path as `manualLogout` (clear AI state, `logout`, `authService.logout`) and navigates to `/login?role=<role>`. Add `superseded` to `expiryMessages` so the login page also shows the notice. Stop polling once triggered.
B5. Tests (vitest): API helper, guard polling and dialog (fake timers), login redirect notice, no polling off portal routes.

## Acceptance criteria

1. With the flag on and Redis available, a second sign-in for the same account makes the first session's next request or poll return 401 `SESSION_SUPERSEDED`, and the first browser shows the dialog within 30 s.
2. The newer session is never affected, including two sign-ins within one second; reloads and token refreshes keep it alive; "remember login" still restores the session.
3. Flag off, no Redis, or a Redis error: behaviour is identical to today.
4. Parent and mobile endpoints are unchanged.
5. All gates pass: backend `ruff`, `mypy`, relevant `pytest`; web `tsc -b`, `npm run lint`, `vitest run --maxWorkers=8`, `npm run build`; repository security and architecture validators.

## Risks and mitigations

- Shared machines or device switching sign users out: intended; the notice explains why.
- Redis outage: fail-open (D-112-04).
- Other tabs on the same machine sign in separately (per-tab Firebase identity) and therefore supersede each other: accepted; the older tab shows the dialog.

## Verification plan

Unit tests above plus a manual two-browser check on staging with `WEB_SINGLE_SESSION_ENABLED=true` (owner enables it).

## Evidence plan

`evidence/notes/CHECKS_<date>.md` with gate outputs.

Implementation is blocked until `approvals/TASK_APPROVAL.md` says `APPROVED` for this plan revision.
