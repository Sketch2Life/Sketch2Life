# FEAT-111 plan
Owner report (2026-12-05): profile creation fails in the Parent app; error code read from the app: SYNTHETIC_PROFILE_CREATION_UNAVAILABLE.
Change: `get_parent_profile_service` also enables creation when env is staging and `staging_synthetic_profiles_enabled` is true. Production stays closed (settings already refuse the staging switch there).
Needs on Railway: env=staging, SKETCH2LIFE_STAGING_SYNTHETIC_PROFILES_ENABLED=true, SKETCH2LIFE_PROFILE_RECEIPT_HMAC_KEY set.
Acceptance: unit test of the gate passes; no push without the owner's word.
