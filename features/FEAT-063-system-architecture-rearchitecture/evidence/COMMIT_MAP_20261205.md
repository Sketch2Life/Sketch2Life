# Commit map: group 2 folded into one commit (2026-12-05)

Local history only, nothing pushed. The unpushed local commits above `1a5bfcf6` were folded by file into three
commits: story (group 2), video and web. Final tree equals the tree of `0d1343ae` plus this file. Old hashes cited in
earlier records resolve through tag `archive/wip-20261205-pre-group2-fold`.

## Folded commits (old hashes)

- `569235aa` feat(story): story script writing, fallback wording and related parent and backend changes
- `15647419` feat(video): layered video motion, voice tempo and pacing measurements
- `715bb49b` feat(story): step timers, offline S6 runner and fewer falsely rejected sentences
- `fe47d75c` fix(web): show inline field errors on Manager and Teacher forms
- `820f8a64` fix(story): smoother narration, fact order, filler and lake place changes
- `4f18acc2` fix(story): accept two vehicle idioms and wheel crossing, clearer vehicle and static prompts
- `b6c9143f` perf(story): fewer grounding listings and skip rewrites that cannot be used
- `f07a22e2` docs(approval): Modal cap 23 USD, ask point 20 USD
- `360b54c3` feat(tools): keep-warm tool for the 2026-12-12 review window, dry run by default
- `fcadd5a4` docs(evidence): story S6 compact live run and spend
- `2d60b04c` fix(story): fill walker4 quiet scenes and drop undrawn opening claims after S6
- `9e1fbd33` fix(story): plan rain and cloud for static subjects and fix the static template collision
- `a26f36be` fix(story): repair wording faults from the S6 grading behind the existing checks
- `a820e7d6` docs(evidence): story S6 re-measure after the fixes and spend
- `8b93936a` fix(story): fill walker4 silence from single approved template sentences
- `7b35cb8f` test(story): align the sentence completeness tests with the stricter schema check
- `0d1343ae` perf(engine): log import and metadata durations of the shared engine cold load

Local merge commits dropped from the line (their teammate content is already in `1a5bfcf6`): `02a77121`, `372a16e7`,
`81b3d973`, `6b7893c1`. Commit `15647419` became the video commit and `fe47d75c` the web commit; a file touched by a
story commit as well went into the story commit.

## Second fold: video and story as one commit each (2026-12-05)

Local history only, nothing pushed. Old hashes resolve through tag `archive/wip-20261205-pre-regroup` (`7ff8c451`).
Commits were rebuilt by file on `1a5bfcf6`; the file sets of the groups do not overlap.

| New commit | Old commits |
|---|---|
| `feat(video): layered video motion, scene walk transition, voice tempo and pacing measurements` | `b2fa5259`, `7ff8c451` |
| `feat(story): story script writing, fallback wording and related parent and backend changes` | `4eb94497`, `2bba686d` |
| `fix(web): show inline field errors on Manager and Teacher forms` | `c30d4830` |
| `fix(admin): classify the duplicate school manager code and give account tests an e-mail throttle double` | `c32f799e` |

The video and story commits need each other: the video commit alone does not load the tests, and the tree after the
story commit loads the backend unit and writer tests without collection errors. Push them together.
