# FEAT-108 plan: Parent mobile fixes found in the staging test

Owner instruction (2026-12-05, verbatim): "check và fix các lỗi hiện đang có đi :V. cái trả về của vnpay khi thanh toán mobile thì lại trả về web :V. fix cái đó luôn"

## Changes

1. **Invitation false error.** The invitation lists return only INVITED rows, so a lesson or group invitation that was
   accepted or declined leaves the list. `respondToInvitation` then shows "Máy chủ chưa xác nhận thay đổi lời mời".
   Fix: after a refreshed list and no API error, an invitation that is no longer INVITED counts as confirmed.
2. **Missing session shown as a network error.** `ParentApi.request` maps every non-HTTP failure to NETWORK_ERROR.
   Fix: a missing session maps to its own error with a sign-in message.
3. **VNPAY return goes to the web.** One `vnpay_return_url` serves every checkout, so the browser opened from the
   mobile app lands on the web page. Fix: `QuotaCheckoutInput` gets `return_target` (`web` default, `mobile`).
   For `mobile` the VNPAY return URL is an HTTPS bridge on the API host
   (`/api/payment-callbacks/v1/vnpay/return/mobile`) that opens `sketch2life-parent://payment-return?invoice=...`.
   The bridge trusts nothing from the query; the app reconciles the invoice with the existing reconcile call.

## Acceptance

- Unit tests for the three changes pass; existing quota and payment tests still pass.
- The mobile checkout request sends `return_target: "mobile"`; the web request is unchanged.
- The bridge page contains the deep link only for a valid invoice id and never echoes other query values.

## Revision 2 (owner, 2026-12-05: "fix thêm 1 và 2", and the same-browser logout)

- A lost session is `AUTH_REQUIRED` (401); a failed token refresh over the network stays `NETWORK_ERROR`.
  `getIdToken()` throws a typed `AUTH_REQUIRED` error without a session, `refresh()` throws `AUTH_NETWORK_ERROR` on a network
  failure, and one helper (`tokenFailure`) is used by `ParentApi.request`, the playback probe and `ParentHttpTransport`.
- Web logout across tabs of one browser: already fixed in `5f58d792` (Firebase identity kept per tab). Re-read, no further change.
