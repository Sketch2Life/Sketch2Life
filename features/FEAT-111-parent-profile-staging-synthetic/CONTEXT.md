# FEAT-111 context
On the deployed staging backend, `POST /v1/parent/profiles` answered 409 `SYNTHETIC_PROFILE_CREATION_UNAVAILABLE`, so the app showed a generic error on "Tạo hồ sơ". The Parent route allowed creation only for env local/test with the pilot switch, and ignored the staging switch added in FEAT-107.
