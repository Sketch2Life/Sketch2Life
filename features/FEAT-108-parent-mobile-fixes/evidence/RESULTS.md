# FEAT-108 results (2026-12-05)

| Check | Result |
|---|---|
| Backend: new `test_vnpay_mobile_return.py` plus quota, payment, settings and provider tests | pass |
| Backend: `test_school_payment_reconcile_route.py` (2 cancel tests) | fail before and after; they expect `cancel_expired_vnpay_invoice(id)` while the route passes `user_requested=True` (added in 397d1ebc). Not part of this change. |
| Mobile: `vitest run tests` | 424 passed, 41 files (revision 2 included) |
| Mobile: `tsc --noEmit -p tsconfig.typecheck.json` | no errors |
| Invitation fix | not covered by an automated test (logic sits in the controller hook); to be checked in the app |
| VNPAY return in the app against the deployed backend | not run: needs the backend deployed and `SKETCH2LIFE_VNPAY_IPN_URL` on the API host |
