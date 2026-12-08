# Task approval

- Status: APPROVED
- Approver: Owner
- Approved scope: (1) a new opt-in Parent share field AGE_MONTHS ("Tuổi chính xác (tháng)") next to DISPLAY_NAME, AGE_BAND and INTERESTS_SUMMARY, across contract, domain, database CHECK constraint (one Alembic migration), Parent mobile share screen, Teacher web API and share panel; (2) when an active share grant includes AGE_MONTHS, the class (managed) profile age follows the Parent age: on Teacher accept and whenever the Parent later saves a new age, as an appended, audited profile revision; (3) bug fix: the shared AGE_BAND is always empty because Parent profile revisions are stored with a null band; derive the band from the Parent age_months; (4) bug fix: one real click on "Chỉnh sửa" on the Teacher lesson page submits the form (the edit and save buttons share one React node); local tests first; no push and no deployment until the owner asks.
- Plan revision: 1
- Approved at: 2026-12-08 (owner chat: share the exact age so the class age stays in sync; the migration is accepted; run the job in one Fable session)
- Notes: This reverses the FEAT-114 revision 6 note "exact age months stay unshared": exact age is now shared only when the Parent ticks the new field. SRS Rev83 records the change after review (coordinator edits the SRS, not the Fable session). Fable permission covers this one job; the session is closed after it.
