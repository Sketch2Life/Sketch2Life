# Task approval

- Status: APPROVED (owner, in chat, 2026-11-27) for `plan/BUILD_ORDER.md`: the CPU engine route of Rev 4 to 7, the
  one-level drawing guide and the two rule changes below
- Branch: `feature/feat099-cpu-video-engine`, made from `dev` at `f8eaaa89`
- Request (owner, in chat, 2026-11-27): fix the video motion ("vid gen ra đang bị kiểu lúc cần chuyển động chân thì ko
  chuyển động, đầu thì quá curse"), add some physics, keep only the older drawing-guide level, research and plan.
- Owner on Rev 1 (2026-11-27): research the video fix further and plan one build followed by one test, because it
  is expensive ("dựng 1 lần, rồi test, v tốn lắm").
- Owner on Rev 2 (2026-11-27): a detailed plan and deeper research on video that keeps the child's strokes, still
  moves like physics, and is stable in quality ("plan chi tiết ra, research kỹ hơn ...").
- Owner on Rev 3 (2026-11-27): judge the video quality; the split only serves animals; find one method for all
  topics with stable quality and speed, research further.
- Owner on Rev 4 (2026-11-27): with motion only, how is knowledge delivered, and with just the CPU? Research more.
- Owner on Rev 5 (2026-11-27): what about a subject outside the prepared ones? How would it work? Research and plan.
- Owner on Rev 6 (2026-11-27): the video also needs the child's interests, notes and age considered, so that knowledge
  and video fit; research that too and plan ("vid cần kiểu nghiên cứu thêm về sở thích, note, tuổi của trẻ ...").

## Approval (2026-11-27, owner, verbatim)

> 1. theo hướng engine cpu thử, trc tiên thì commit mấy này lên đã, xong rồi tạo 1 nhánh mới clone từ này ra để làm,
> 3. bỏ cái gợi ý đó ra, lấy cái 6-10 thôi, 4. ok
>
> commit và push lên trc, sau đó đổi nhánh khác clone từ nhánh này ra và tiến hành implement

The numbers answer the summary's questions:

| # | Question | Answer |
|---|---|---|
| 1 | CPU engine (Rev 5 to 7, needs an SRS amendment) or the video model (Rev 2)? | CPU engine, as a trial |
| 2 | Do step 1 (interest filter, age rules) first? | not answered; the plan's order is followed |
| 3 | Remove the 3-to-5 drawing-guide level now? | yes, keep only the 6-to-10 one |
| 4 | Invite 3-to-5 year olds to count in the video, and send excluded topics to the model? | yes to both |
| 5 | Commit FEAT-098? | yes; done on `dev` |

## T1 (2026-11-28, owner, verbatim)

> Ổn, làm tiếp S7

Given after the previews of `evidence/engine/` and the question whether they are good enough to start S7. It covers the
S7 work on the CPU. It does not cover a GPU run: that batch is listed in `plan/GPU_BATCH_S7.md` and still to be asked.

## Rev 8 (2026-11-28, owner, verbatim)

Asked: approve Rev 8 so that P0 (scoring code, no GPU) can be built?

> Duyệt, làm P0

Then, while P0 was starting:

> làm từ đầu tới cuối đi

And next:

> làm từ đầu tới cuối rồi hẵn test

Order that follows from it: build P0, P2, P3, P4 and P5 first (with offline tests written as the code is), then test,
so the measuring batch (P1) and the choice of route (G1) come after the build, and the build keeps the route
switchable.

Read as: carry on through all of `plan/PLAN_REV8.md` (P0 to P5), taking the plan's recommendations where it asked the
owner to choose (hidden areas may be filled; a reviewed background set). This reading is the builder's; the owner may
narrow it. It does not by itself spend GPU credit: each Modal batch is still listed and asked before it runs, as the
plan says. It does not cover commits, pushes, signing the SRS amendment, or the owner's own gates (G1, T1).

## GPU batch P1 (2026-11-28, owner)

Asked: approve the measuring batch and the background set of `plan/GPU_BATCH_P1.md` (deploys to the `dev` Modal apps,
SAM 3 download, painting, reading, cutting; estimated 10 to 15 L40S minutes with a cap of 20 for steps 4 to 6, at most
15 for the backgrounds), after the owner checks the SAM 3 token. The owner chose, verbatim:

> Duyệt chạy GPU

It covers the steps of that file only. It does not choose the route (G1), approve any painted picture, or cover a video
run (T2), commits or pushes.

## Small second batch and one video outside the app (2026-11-28, owner)

Asked: a small GPU batch (deploy the new box question, read 48 drawings again, stop the shared reading worker as soon as
the reads are done and no other request uses it, then cut by box on L4; about 11 L40S minutes with the stop, about 21
without, plus a few L4 minutes). The owner answered, verbatim:

> 1. ok, thử chạy sao cho ra 1 vid hoàn chỉnh từ đó xem, ko cần trên app

Read as: yes to that batch, and carry on until there is one complete video made with the `layers` engine, outside the
app. The video uses what the pipeline needs on `dev` (part reading, part cutting, the CPU narration function) and is
assembled on this machine from a synthetic drawing. Draft backgrounds may appear in it, for the owner to look at only.
It does not approve any picture into the product, choose the route (G1), or cover commits or pushes.

## Rev 9 (2026-11-28, owner, verbatim)

Asked: approve `plan/PLAN_REV9.md` with a reviewed picture library as the source of backgrounds, and start.

> Duyệt, bắt đầu làm
> làm từ đầu tới cuối r hãy test

Read as: build all of Rev 9 (P1 to P5) with choice A (reviewed library), then test at the end; the stop at T1 before
painting is replaced by one check at the end. As with Rev 8, it does not by itself spend GPU credit: the painting and
the writer deploy of P4 and P5 are listed and asked before they run. It approves no picture, and covers no commit, push
or SRS signature. Tests are still written with each change.

## Rev 10 (2026-11-28, owner, verbatim)

After watching `evidence/full_video/rev9-bee.mp4`:

> con ong trong đó vẫn đang bị 1 cái bug, đó là bay ngược, ngoài ra thì bị xác định là có 6 chân, trong khi là chỉ có 4 và 2 cái râu, cái râu cũng ko nói, đưa kiến thức, cần fix lại mấy cái đó luôn

Read as: fix these now (`plan/PLAN_REV10.md`), test first, and make the video again. The new narration sentences are
spoken by the CPU narration function. It covers no deploy, GPU run, approval of the card or a picture, commit or push,
and does not answer the question on the painting batch (`plan/GPU_BATCH_REV9.md`).

## Not covered by this approval

- Signing the SRS amendment: a draft is written; the engine is not the default video path until the owner accepts it.
- GPU (Modal) runs: asked for before the first one, with the batch listed.
- Release of the new profile fields without the legal check named in Rev 7 section 6.
- Commits and pushes on the new branch: only when asked.
