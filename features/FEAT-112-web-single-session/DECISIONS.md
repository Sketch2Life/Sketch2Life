# Feature decisions

- D-112-01 (rev 2): Session identity is a client-generated id in header `X-Web-Session-Id`, created at each sign-in. Rev 1 used the Firebase `auth_time` claim; Codex terra review (2026-12-06) showed it cannot separate same-second sign-ins and would also affect Parent routes that share `get_verified_adult`.
- D-112-02: Redis key `s2l:websess:<sha256(uid)>` holds the newest claimed id plus `claimed_at`, TTL 13 h. A request whose valid header differs from the stored id is superseded. A missing key or missing header means allowed.
- D-112-03: Claim is last-writer-wins; the newest sign-in always owns the session.
- D-112-04: Fail-open. No `redis_url`, a Redis error or a timeout allows the request and logs a warning without identifiers.
- D-112-05: Feature flag `web_single_session_enabled`, default false; enabled per environment by config.
- D-112-06: Enforcement needs the header, so Parent, mobile and old web builds are untouched.
