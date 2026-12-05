# FEAT-110 context

Follows FEAT-109 on branch feat/parent-groups-feedback-support. Two parts: (A) the Parent sketch guide reads its drawing from the approved SVG catalog in object storage (R2) instead of the files bundled with the backend; (B) the Parent app talks to the live `/v1/parent/share-grants` routes for sharing a child's profile and for the list of lessons taught.
The earlier gap note said these routes did not exist. That was wrong: the Railway OpenAPI hides them, but they answer 401 without a token (checked 2026-12-05).
