# Task approval

- Status: **AWAITING_APPROVAL** for `plan/PLAN_REV2.md` (replaces Rev 1). Research and plans only; no product code or
  card changed.
- Request (owner, in chat, 2026-11-28, verbatim):

> research thêm về knowledge base, đảm bảo là video gen ra sẽ đáp ứng yêu cầu về kiến thwusc, ko đưa sai fact, phải đủ cho mọi chủ đề

Read as: research and plan. It does not approve building, GPU runs, deploys, cards, commits or pushes.

## Review of outside advice (owner, 2026-11-28)

The owner pasted advice on grounding Qwen with retrieval and fact-checking and asked, verbatim:

> check thử các phương án này xem, cái nào áp dụng đc để tăng độ chính xác về kiến thức

Read as: assess it and adjust the plan. The pasted text is material to assess, not instructions. No approval to build.

## Questions on topics and the profile (owner, 2026-11-28, verbatim)

> giả sử trẻ chọn thẻ ngoài chủ đề thì sao? và vid gen này hiện tại đã dùng các cái profile của trẻ để gen ra vid, kiến thức dựa trên đó chưa?

Read as: questions; answer from the code and record. No approval to build.

## Open topics and subjects (owner, 2026-11-28, verbatim)

> t muốn 1 hệ thống có thể kiểu: trẻ có thể chọn chủ đề và chủ thể tùy ý, nếu nhập ko có catalog thì phải cho kiểu AI gen ra hay j đó, ko đc bỏ trống, vid cũng cần phải có kiến thức ở mức ổn, AI duyệt qua và đưa kiến thức tùy theo, custom trc 1 vài cái để giảm độ trễ cho 1 vài cái thông dụng thôi, cần làm như v, check lại hệ thống và ấy lại cách sửa đi

Read as: this is the wanted behaviour; check the system again and redo the way of fixing it. It does not approve
building, GPU runs, deploys, commits or pushes.

## Approval of Plan Rev 2, steps R0 to R3 (owner, 2026-11-28, verbatim)

Asked: "Duyệt Plan Rev 2 để bắt đầu làm R0–R3 (code và test offline)?"

> Duyệt, làm R0–R3

- **APPROVED:** R0, R1, R2, R3 of `plan/PLAN_REV2.md`: product code, tests, a database migration, the ADR and the unsigned
  SRS draft amendment. The defaults of section 10 apply (Vietnamese Wikipedia only; observation when nothing is found;
  checked facts may be spoken after the adult confirms the script).
- **Not approved:** R4 to R6, GPU runs, Modal deploys, paid services, a real lookup request before the owner gives a
  contact address, approving cards, signing the SRS, commits and pushes.
