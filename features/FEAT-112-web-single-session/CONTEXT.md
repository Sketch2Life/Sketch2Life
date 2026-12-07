# Feature context

- Status: APPROVED (plan revision 2)
- Owner: Owner
- Goal: on the web portals (Teacher, School Manager, Platform Admin) one account has one live sign-in. A newer sign-in ends the older one, and the older page shows a blocking notice.
- Scope: backend Redis registry + two endpoints + enforcement in `get_verified_adult`; web client claim, polling, notice. Web only.
- Non-goals: Parent account and mobile (separate approach later); changing the SRS; push notifications; device management UI.
- Dependencies: Firebase `auth_time` claim, `redis_url` setting (already used by `email_throttle.py`), `SessionLimitGuard` on web.
- Risks: users who share a machine or switch devices are signed out by design; Redis outage must not block sign-in (fail-open).

## Context snapshot

- SRS check (2026-12-06, canonical SRS on `origin/deploy/staging-cloud`): no requirement allows or forbids concurrent web sign-ins. FR-O-06 (server-side limits per account/IP) and FR-T-14 (revoke old tokens on reassignment) are the closest and are not contradicted. The SRS is not edited by this feature.
- Current code: `get_verified_adult` (`backend/src/sketch2life/interfaces/http/be1_runtime.py`) is the single verification point for 34 routers; it verifies the Firebase ID token with `check_revoked=True` and keeps no session state.
- Web `SessionLimitGuard.tsx` already enforces 30 min idle and 12 h maximum age and shows a notice on the login page through `takeExpiryNotice`.
