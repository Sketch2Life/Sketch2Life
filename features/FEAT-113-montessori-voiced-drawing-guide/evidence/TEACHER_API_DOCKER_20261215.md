# Teacher guide customisation against the real API in Docker (2026-12-15)

Method: a separate compose project (`s2l-guide-test`, its own throwaway Postgres 17 and data volume, port 58200) next to the owner's
`sketch2life` stack, which was left alone. The existing `sketch2life-api` image ran the backend source from the working tree
(read-only mount). The env had no Modal, Firebase, SMTP or S3 values. The migrations of the local bootstrap ran on the empty database,
and a teacher and a parent row were inserted by SQL.

Only the Firebase token check was replaced, by a test-only entry point that reads the bearer token as the subject. The router, the
role check against `be1_adult_identities`, the packs, the store and the photo re-encode were real.

| Check | Result |
|---|---|
| No token / parent token / teacher token on `GET /subjects` | 401 / 403 / 200 (list of subjects) |
| Photo upload as teacher; as parent; a non-image | 200 (`up_` id, aspect 2.0) / 403 / 422 `GUIDE_CUSTOM_PHOTO_UNREADABLE` |
| Save draft (text, 2 marks, focus, YouTube link) | 200; preview has the new text, 1 `youtube-nocookie` embed with start/end, a 2-stop tour; 3 new voice clips listed as missing |
| Parent guide before publish | still the built-in text |
| Bad drafts: other video host, clip 40 s, mark outside the photo, unknown photo | 422 `GUIDE_CUSTOM_INVALID` with a code per problem |
| Publish, then parent `POST /sketch-guides` | custom text, embed and tour shown |
| Parent fetches the uploaded photo; an unknown id | 200 `image/jpeg` / 404 |
| Restart the api container | draft, published state and photo still there (named volume) |
| Unpublish | parent back to the built-in text |

All 22 checks passed. Not covered: the Teacher Web page against this API (it needs a Firebase sign-in), and the voice for new text
(not rendered; the app skips voice when the file is missing).
