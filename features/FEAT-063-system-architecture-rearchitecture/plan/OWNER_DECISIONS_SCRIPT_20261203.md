# Owner decisions: story-script thinking plan, 2026-12-03

Feature: FEAT-063. Plan: `STORY_SCRIPT_THINKING_PLAN_20261203.md`, SHA-256 `2D97916E6749F9A33002C1A125C3CF1439DE29E516A6A158219CC9F2262B0F02`. Source: project owner, direct chat request, 2026-12-03. The plan text is unchanged; where a condition below differs from the plan, this record governs.

| OD | Decision |
|---|---|
| 1, 4, 6, 7, 8, 12 | As proposed to the owner (table below). |
| 2 | Conditional. The child's name may replace the appositive form ("Na, chú chó nhỏ, …"), but the subject word itself must still appear in at least two scenes, so that the child still hears the word being taught. |
| 3 | Conditional. A mixed story (model and template scenes) is allowed only if the assembled story passes every whole-story check: obstacle continuity across model and template scenes, a consistent name and call word, the subject-word rule, and G2 on the full assembled text. A prior receipt of a template does not cover model scenes. Otherwise the whole story is the template. |
| 5 | As proposed (store the source, do not show it to the teacher, keep `STAGING_NOT_USED`), with a condition: storing the story source in the database counts as a schema change. It needs an update of `artifacts/DATA_TABLE_REGISTER.md` and a separate approval line unless the plan already covers it. The plan does not name the register, so stage S5 waits for that separate approval. |
| 9 | Modal cap 14 USD. Work stops and the owner is asked when 11 USD is spent. |
| 10 | Raw model drafts of the synthetic cases may be captured. They stay outside Git and are deleted after the evaluation. |
| 11 | Conditional. An obstacle added by the model is allowed only if the story passes the Rev7 item C rule: the obstacle prop is declared from the obstacle scene through the resolving scene, a resolving sentence names it, and the resolving action is a verb the engine draws. Being in the catalogue and drawn is not enough. |

## The proposals accepted without change

- OD-1: the narration names a prop colour only as the fixed drawn picture has it; no new colour variants.
- OD-4: new fallback wording is drafted and approved sentence by sentence by the owner before use; the train uses an existing place, with no catalogue change.
- OD-6: greedy decoding stays.
- OD-7: the targets of section 5.2 stand; the owner rates the 20 sampled stories.
- OD-8: Codex `gpt-6.1-terra` medium implements; a stronger model for a hard stage is asked for at that time.
- OD-12: `LESSON_NOT_FOLLOWED` is a separate task.
