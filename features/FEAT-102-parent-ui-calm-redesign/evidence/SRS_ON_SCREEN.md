# What the current SRS asks a parent screen to say (checked 2026-11-29)

Source: `FEAT-063` SRS v2.7-draft. These stay on screen; none of them may be removed for fewer words.

| Where in the SRS | A screen must |
|---|---|
| §10.1 (artwork privacy) | warn the adult, with a preview, before the picture goes to a provider; text in a drawing can identify a child |
| §5.1 step 5, FR-P-12 | tell the adult when the picture does not match the chosen topic or lesson, with the two ways out |
| §5.1 step 6 | show the transcript to correct, and the subject with its features and uncertainty |
| §5.1 steps 7 and 11, FR-P-06, FR-P-08 | show the context and the final story before the adult confirms |
| FR-P-07 | keep the rewrite limit visible where a rewrite is asked |
| §5.1 step 13, FR-P-09 | offer finish or regenerate, with the limit; a regeneration hides the old video and uses quota |
| use case "quota" (§19) | show the remaining video requests before a full video is accepted; when none are left, say why and which period |
| §21 run screen | say when the adult has to act; show no made-up percentage |
| error table (`AI_COST_LIMIT_REACHED`) | say the system cannot take the request for now and that no quota was used |
| FR-P-10, NFR-13 | stages and errors understandable in Vietnamese, with no model diagnostics |
| NFR-20 | screen-reader labels, enough contrast, errors as text, upload as the way in when camera or microphone is refused |
