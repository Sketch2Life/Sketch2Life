# Commit map of the safety filter squash, 2026-12-04

Feature: FEAT-063. The 114 local commits after `901a5b37` were squashed into three local commits. Nothing was pushed.

- Original last commit: `313d8aa0`, kept by the local tag `archive/wip-20261204` (and the bundle `../sketch2life-wip-20261204-presquash.bundle`).
- `story`: `f532ebe9` (113 files), then `video`: `90a306fe` (38 files). Web, mobile and backend changes went into the nearest of the three groups.
- `safety`: the commit that adds this file, on top of `video` (218 files). It is amended when the filter is fixed, so find it by its subject, not by a hash.
- The split is by file, not by hunk. A file touched by any safety commit is in `safety`, together with its story or video changes.

## Hashes cited in repository documents

| Original | Subject | Now in | Citing files |
|---|---|---|---|
| `ba7e82b3` | wip(safety): the teacher web sends the unsuitable-video reasons the backend accepts and explains a spent video cap | safety | 1 |
| `bbc35608` | wip(safety): a blocked video with no attempt left tells the teacher to start a new run | safety | 1 |
| `89d84c10` | wip(docs): draft of the new fallback wording for owner review (stage S4) | story | 1 |
| `5c77bd2b` | wip(docs): revised fallback wording and the owner's first decisions on it (stage S4) | story | 1 |
| `6ced7d19` | wip(safety): a malformed drawing check has its own code and a video that cannot start says nothing was lost (W1 backend, W5) | safety | 1 |
| `5672c8b7` | wip(docs): the teacher response schema joins the scope of W2 | safety | 1 |
| `7876900f` | wip(writer): the lesson visual worker accepts the 4-8 steps of SRS 31.21, and the image pin tests match the approved stacks | story, video | 1 |
| `373c5668` | wip(safety): a separate question for grids of final video frames, and the tool that evaluates it (G4 S1) | safety | 1 |
| `e3db3bf4` | wip(tests): old backend failures fixed and the migration pins read from a fresh upgrade; the demo OpenAPI builds again and Firebase failures log their error code | story, video, safety | 1 |
| `ea1877d4` | wip(tests): running test of the Parent mobile video-unsuitable flow; 3 tests fail on app defects | story, safety | 1 |
| `3e349d59` | wip(backend): old-test decisions: legacy rewrite shares the story-rewrite safety and recovery rules, draft gate checks every text field, topic route filters excluded subjects, tests follow HEAD | story, safety | 1 |
| `a8867e03` | wip(docs): evidence for the old-test decisions and a note for the migration author | story | 1 |
| `30102756` | wip(tests): five stale Parent mobile assertions follow the activity suggestions and guide flows the app has | story | 2 |
| `b2de6b42` | wip(docs): draft plan of the safety image test set, open gaps of the safety filter, web demo check and rewrite safety verification | safety | 1 |
| `27527bf2` | wip(docs): draft plan of the code check of caption and part-label text | safety | 1 |
| `48007e24` | wip(web): the Teacher run page reloads after a stale unsuitable mark; tests of the drawing refusal and of the mark retry | safety | 1 |
| `3334f8bb` | wip(safety): a final-frame PASS counts only for the exact grid bytes and sampling policy that were checked | safety | 1 |
| `a8da74d5` | wip(story): a scene the model writes whole into every string is read once | story, safety | 1 |
| `692573f2` | wip(mobile): the Parent app reloads after a stale unsuitable mark; decisions on the story session and the completeness tests | story, safety | 1 |
| `f94cebbd` | wip(video): standalone code check of drawn text with the part-label rule, not wired | safety | 1 |
| `42f48ade` | wip(video): keep the unknown re-check budget per run, video and grid across resumes | safety | 1 |
| `a097eb95` | wip(story): idea goal in the default sheet, part terms, family verbs, concrete rewrite notes, lister scope, bus fallback | story, safety | 1 |
| `14015328` | wip(safety): a stored PASS counts only under the current receipt policy binding | safety | 1 |
| `c6eb905f` | wip(safety): decision identifiers of G0, G1 and G2 follow the receipt rule version | safety | 1 |
| `c1e5e441` | wip(docs): S4 measurement of G4 on text-free frames, all 140 calls | safety | 1 |
| `06908f13` | wip(safety): multi-word hard-rule phrases match per syllable, accented or plain | safety | 1 |
| `a9820f95` | wip(story): the writer prompt drops the slow-motion word workaround | story | 1 |
| `4022c848` | wip(safety): O3 drawn-text code check, off by default | safety | 1 |
| `76409d37` | wip(docs): K05 text-set run proposal, blocker re-check and the owner decision on one blocked word | safety | 2 |
| `2bb956d9` | wip(safety): enable the drawn-text code check in the dev video worker | safety | 1 |
| `6819e12e` | wip(docs): proposal to fix the story safety question after K05, with held-out cases | safety | 1 |
| `c16a3d47` | wip(safety): new story safety question, per-line check and all displayed lines on the plot path | safety | 2 |
| `cbc16103` | wip(safety): K05 follow-up - non-Vietnamese lines are UNKNOWN by code, per-line check everywhere, story receipts version 2 | safety | 1 |
