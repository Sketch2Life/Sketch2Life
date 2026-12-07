# Task approval

- Status: **AWAITING_APPROVAL** for `plan/PLAN_REV2.md` (replaces Rev 1). Research, offline measurements and the plan
  only; no product code for this feature.
- Request (owner, in chat, 2026-11-28, verbatim; it interrupted the FEAT-100 R0 to R3 build):

> t cần cái này nó phải là 1 pipeline AI hoàn chỉnh luôn đi, cho qwen viết kịch bản gồm các thông tin, kiến thức, cần cái gì, sau đó sẽ gửi 1 cái cho flux, ảnh cho sam, flux gen ảnh nền, sam sẽ cắt ảnh ra, sau đó thì ghép lại vs nhau cùng vs lại cái kia để cho ra đc video, ko dùng kiểu soạn trc nữa, sẽ cho AI quyết toàn bộ, tối ưu AI như trên,
>
> dùng mấy cái này để ép đầu ra, có đánh giá kịch bản, kiến thức sơ bằng AI 1 lần nữa trc khi mà duyệt, cần 1 pipeline AI đi từ đầu tới đuôi như v, thử research và viết plan xem, video thì cứ như trc, 1 video kiến thức, đảm bảo đủ các cái như: kiến thức ok, hình ảnh, chất lượng, tốc độ, research và viết cho t 1 plan đi

- Between the two parts the owner pasted an earlier review table of grounding options (structured outputs, grounding,
  code checks of quotes, a Qwen check, search). "Mấy cái này" is read as those methods for forcing and checking output.
- Read as: research and write a plan. It does not approve building, GPU runs, deploys, commits or pushes.

## Plan Rev 2 request (2026-11-28, verbatim)

> lên cả plan tối ưu luôn trong đó đi, research tối ưu thêm về tốc độ, vllm, mã hóa j đó, nhanh là đcư

- Read as: put a speed plan into this plan, research more (vLLM, encoding and the rest), speed first. It does not
  approve building, GPU runs, deploys, commits or pushes.

## Approval to build (2026-11-28, verbatim)

> Ok, implement, chạy từ đầu tới cuối r hẵn test

- **APPROVED:** build `plan/PLAN_REV2.md` from start to end (phase S and the code of P0 to P6), then test. Offline
  tests with fake models run during the build.
- Not read as approval of: a deploy, a GPU run, a real Wikipedia lookup (the contact address is not given yet), a
  commit or a push. Each is asked when the offline build is complete.
- Owner decisions of plan section 13 take their defaults.

## Approval to deploy and run P0a (2026-11-28, verbatim)

> Duyệt chạy thử

- Answer to: "deploy to Modal dev and run the quality trial (P0a)? About 40 L40S minutes, cap 60; the deploy puts all
  uncommitted code of those apps up, FEAT-099 and FEAT-100 included."
- **APPROVED:** deploy `language_audio_app.py` and `flux_image_app.py` to the Modal `dev` environment; run
  `evidence/p0/p0a_trials.py` and the P0a painting trial of the second model (plan section 8, "both painting
  models"), with its public weights fetched into the dev model volume. Ceiling 60 L40S minutes in all.
- Not read as approval of: a real Wikipedia lookup, the P0b speed trials, switching the app to the pipeline, a commit
  or a push.

## Approval to finish the gaps, then run (2026-11-28, verbatim)

> 1. Làm nốt đi r chạy

- Answer to: "finish first (SAM for props, check the young-age word limit, 100 scripts with a fake model and 10
  offline videos), then deploy and run P0a; this adds the cutting app to the deploy."
- **APPROVED:** that work, then the P0a approval above with `part_segment_app.py` deployed to `dev` as well. The
  ceiling of 60 L40S minutes stays; the cutting trial's GPU minutes are counted and reported with it.
- Not read as approval of: P0b, a real lookup, switching the app to the pipeline, a commit or a push.

## Outcome of that sitting (2026-11-29, record, not an approval)

- Used 55.4 of 60 L40S minutes (billing report). Deployed the three apps; the language app twice more and the
  painting app once more with fixes found during the sitting. All containers stopped.
- Results: `../evidence/p0/P0A_RESULTS.md`.

## Approval of a short check sitting (2026-11-29, verbatim)

> Duyệt ~15 phút

- Answer to: "run one more short GPU sitting (estimate 15 L40S minutes) to check the fixes and make one whole video?"
- **APPROVED:** that sitting on the apps already deployed to Modal `dev`, with made-up inputs and the FEAT-099 test
  painting: `evidence/whole_video_run.py`. Read as a ceiling of 15 L40S minutes. The painting model stays the deployed
  FLUX 3 klein (the owner was also asked to pick one and has not).
- Not read as approval of: a new deploy, a real lookup, the P0b speed trials, switching the app to the pipeline, a
  commit or a push.

## Outcome of the short sitting (2026-11-29, record, not an approval)

- 14.0 L40S minutes by the billing report read just after (about 15 by container clock times). All containers stopped.
- One whole video built on the second attempt: `../evidence/whole_video/RESULTS.md`.

## Approval to fix the pipeline (2026-11-29, verbatim)

> Sửa mấy đó đi, sửa làm sao để hệ thống gen ra video, chứ ko phải sửa vid

- Answer to: "fix offline, without GPU, faults 2, 3, 5, 6, 7 and 8 of the first video and add a warm-up for SAM?"
- **APPROVED:** those fixes in the product code (`plan/FIXES_AFTER_FIRST_VIDEO.md`), with offline tests. The fix is
  asked to hold for every generated video.
- Not read as approval of: a deploy, a GPU run, a real lookup, a commit or a push.

## Approval to deploy the fixes and make a new video (2026-11-29, verbatim)

> Duyệt

- Answer to: "deploy the story writer and SAM apps again (with all their uncommitted code) and make a new video on the
  GPU? Estimate about 15 L40S minutes; the last sitting was cut at 15, so a ceiling of 20 is asked."
- **APPROVED:** deploy `language_audio_app.py` and `part_segment_app.py` to Modal `dev`; one sitting of at most 20 L40S
  minutes (about 15 expected) that makes one new video with made-up inputs and a FEAT-099 test painting.
- Not read as approval of: deploying other apps, a real lookup, switching the app to the pipeline, a commit or a push.

## Outcome of that sitting (2026-11-29, record, not an approval)

- Deployed the two apps. 18.2 L40S minutes by the billing report read just after. All containers stopped.
- One new video, finished on this computer after the trial script crashed: `../evidence/second_video/RESULTS.md`.

## Approval to cut inside the painter with a bounded wait (2026-11-29, verbatim)

> Gộp + giới hạn chờ

- Answer to: "which part shall I do? (code and offline tests, no GPU)": A and C of `research/SAM_SPEED.md`
  (recommended), only B and C, or later.
- **APPROVED:** A (cut props inside the painting worker) and C (bounded wait, paper cut, cancel), as
  `plan/SAM_IN_PAINTER.md`, offline.
- Not read as approval of: a deploy, a GPU run, a commit or a push.

## Outcome (2026-11-29, record, not an approval)

- Built and checked offline: `../evidence/SAM_IN_PAINTER_CHECK.md`. Nothing deployed or run on a GPU.

## Approval to deploy and measure the cut inside the painter (2026-11-29, verbatim)

> Duyệt đo ~10 phút

- Answer to: "deploy the two apps and measure on the GPU, about 10 L40S minutes (ceiling 12)?" The same message said
  the painter would first get a line recording its peak memory, and that a few L4 minutes would go to trying the cancel.
- **APPROVED:** that line (test first); deploy `flux_image_app.py` and `part_segment_app.py` to Modal `dev`; one
  measurement of at most 12 L40S minutes with made-up picture words, plus a few L4 minutes for the cancel trial, as
  `../plan/SAM_IN_PAINTER.md`, section "The GPU measurement".
- Not read as approval of: deploying other apps, a new whole video, a real lookup, switching the app to the pipeline, a
  commit or a push.

## Outcome of that measurement (2026-11-29, record, not an approval)

- Deployed the two apps. Painter containers 3.1 minutes by the clock, L40S 2.5 minutes by the billing report read just
  after, USD 0.157 in all. All containers stopped, including one that started late for a cancelled call.
- Six gates passed, the cancel gate failed: `../evidence/sam_in_painter/RESULTS.md`.

## Approval to fix prompts and parsers (2026-11-29, verbatim)

> fix lại prompt, parser để nó ổn định, chứ fix offline ích lợi đéo j

- Answer to: "fix the two cutting faults offline (a lost stem, white inside a fence)?" The owner asks instead for the
  prompts and parsers to be fixed so that generation is stable.
- **APPROVED:** `../plan/STABLE_OUTPUT.md`: prompt and reader changes in the product code, with tests.
- Read as: an offline-only repair is not enough; the result has to hold on the models. A deploy or GPU run is not
  named, so it is asked with its estimate and ceiling when the code is ready. No commit or push.

## Outcome (2026-11-29, record, not an approval)

- Built; checked on stored real answers and the test suites: `../evidence/stable_output/RESULTS.md`. Nothing deployed
  or run on a GPU; the new writer prompt is not tried on the model.
