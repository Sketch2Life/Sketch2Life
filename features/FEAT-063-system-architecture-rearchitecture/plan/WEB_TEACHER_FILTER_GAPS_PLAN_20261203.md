# Plan: remaining teacher web gaps of the safety filter, 2026-12-03

Feature: FEAT-063. Status: **AWAITING_APPROVAL**. Implementation needs an approval line in `approvals/TASK_APPROVAL.md` that names the SHA-256 of this file. Implementer: Codex `gpt-6.1-terra` medium (owner request). Source of the gaps: the partial audit `DAY43-WEBFILTER` of 2026-12-03; its first fix is commit `ba7e82b3`.

## Limits

- Edits only under `apps/web/src/**`.
- **No visual change.** No new screen, layout, component, style, class, colour, icon, image or other asset; no CSS file is edited. Allowed: Vietnamese text, and showing such text in an alert or waiting element that the screen already uses. If a gap needs anything else, it is not built: it is reported. A change of visuals follows the asset approval process of `AGENTS.md` step 6.
- No backend, contract, endpoint or field change. A gap the present answers cannot support is reported with the missing field or code.

## Gaps

For each: first cite the backend answer (file and line) that tells the web this case. Without such an answer, report only.

| ID | Case | Wanted for the teacher |
|---|---|---|
| W1 | The drawing check ends with an unknown outcome | Text that says the picture could not be checked and what to do next |
| W2 | A new upload is refused because the one retake is used | Text that says so and that the run must be cancelled and started again; the remaining retake count is not exposed today |
| W3 | A check is running again after an unknown verdict | Text in the existing waiting element that says the check is being repeated |
| W4 | Video blocked by safety or by the final-video publication check | Text that separates "go back to the script" from "no video attempt left: cancel and start a new run" |
| W5 | A checker is unavailable (503) | Text that says nothing was lost and to try again later, only where the answer identifies the checker; otherwise the present generic text stays |

No message shows a code, a reference or anything the child or teacher typed or drew. No action is offered that the backend refuses in that state.

## Acceptance

- Each of W1 to W5 is either fixed with a test that fails before and passes after, or reported with the cited reason.
- `npx tsc -b`, `npm run lint` and `npx vitest run --maxWorkers=8` in `apps/web` pass with no new failure; `git diff --check` passes.
- The diff holds no `.css` file and no asset, and adds no class name.
- The report lists every new Vietnamese string for the owner's review and states what was not checked in a real browser.
