# FEAT-123 — staging-work integration and mobile review

Target: feature/feat113-on-deploy, the checkout serving the previously verified T02 editor. Source: feature/feat113-on-staging-work (verify remote ref before merge). Preserve uncommitted project changes and T02 repairs. No push requested.

Acceptance criteria
- Merge the named incoming branch into the target, preserving unrelated working-tree changes and source provenance. Resolve conflicts only with source evidence; security validation before any merge commit.
- Boot existing Pixel emulator with its saved account data, launch the merged mobile client, authenticate via Google where available, and verify lesson slides and progressive drawing guidance.
- Exercise lesson slide navigation and drawing steps; report observed media or UI problems. Video testing excluded at owner's request.
- Record actual branch/revision, test environment, results, and any blockers. Canonical SRS FEAT-063 Rev67 FR-P-11/13 and BR-42/43; unsigned, no requirement change.


Follow-up: share the existing local FEAT-120 fish lesson with the same Parent account that already receives the cat lesson, accept the invitation, and open and navigate its slide deck on Android. Exclude video playback and public publication.
