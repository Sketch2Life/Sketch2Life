# Parent Video Quota Plan (FEAT-104, revision 1)

- Status: IMPLEMENTED, see `../evidence/RESULTS.md` (`../approvals/TASK_APPROVAL.md`)
- Request (owner, 2026-11-29, verbatim): "bỏ đi, chuyển sang pull nhánh này về, add cái quota vào, ko làm cái này
  nữa, hiện nhánh này có quota nè, lấy và nối vào parents |feature/fe-mobile-remediation"
- Source: `origin/feature/fe-mobile-remediation` at `9ccbc4d7` (backend quota: `297f2849`; app: `9ccbc4d7`), merge base
  `551ed0ba`

## Approach

Only the quota is ported onto `feature/feat099-cpu-video-engine`. A trial merge of the whole branch conflicts in about
90 files and would also bring Phase B and C work; it is not done.

## Tasks

1. **Backend: a video request consumes one unit.** Take `billing_quota_admission.py`, the additions to
   `quota_commerce.py` (unchanged here since the merge base), the `billing` value of `story_video_adapters`, the two
   included-units settings, and the composition in `app.py` and `sweep_worker.py`. Our own `video_worker.py` also
   passes its session factory. Their three tests come with it. Default stays `unconfigured`.
2. **App data:** quota types, the five read routes' and two command routes' client, ports, use cases,
   `parentQuota.ts` and its test.
3. **App screens:** quota controller state, Hồ sơ → "Lượt tạo video", the quota-exceeded notice on the video step with
   a way to the quota screen and back. The quota screen keeps the branch's behaviour in the calm style of FEAT-102
   (fewer words, current palette).
4. **Checks:** ported tests, app test run and type check, backend tests against the `HEAD` baseline, repository
   security check, screens looked at in the preview harness.

5. **Free units shown at once:** reading the personal balance grants the month's included units first, with the same
   idempotent method a video request uses. The organization and Platform Admin reads stay as they are.

## Acceptance

| # | Check |
|---|---|
| 1 | With `story_video_adapters=billing`, one accepted video request records one unit; the same key records no second one |
| 2 | With no unit left the request is refused with `VIDEO_QUOTA_EXCEEDED` and nothing is dispatched |
| 3 | The default setting behaves as before |
| 4 | The Parent app shows the server's balance and grants, and the exceeded notice leads to that screen and back |
| 5 | Checkout buttons appear only for providers the server enables (real payments are off by default); an open invoice blocks a second checkout |
| 6 | No new test failure against `f6d967b0`; the type check passes |
| 7 | A parent who has requested no video sees the month's free units; reading twice grants once; 0 configured units grant nothing |

## Not in this revision

- Merging the rest of the branch (Phase B and C, drawing guide, lesson changes).
- Teacher and School Manager quota in the app; any real or sandbox payment run; GPU runs.
- SRS: this branch's SRS (to Rev67) leaves quota purchase open (Q193); the source branch records the owner's decision
  (Rev70, §31.20). The SRS is not edited here.
- Commit and push (asked for afterwards, see the approval).
