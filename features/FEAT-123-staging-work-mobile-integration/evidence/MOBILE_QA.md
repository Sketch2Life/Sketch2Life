# Mobile QA

- Local merge: `12c248a9` on `feature/feat113-on-deploy`; incoming staging-work is an ancestor. T02 local changes were replayed. Merge was local at the time of QA.
- Local API rebuilt and health endpoint returned OK. Android development client on Pixel 10 emulator bundled from the merged worktree, with Metro on port 8087.
- Google sign-in succeeded through the saved account. QA used the existing child selection without modifying child data.
- Shared lesson library exposed one lesson, Buổi vẽ con mèo (bài thử cho phụ huynh). Opened the 17-slide deck; checked navigation, text, illustration, drawing guide on slide 11 (all 10 steps, scroll and zoom), and answer reveal on slide 12.
- Opening a second full lesson was blocked by availability: all 15 curriculum packs were DRAFT with no approved hashes; the roadmap cards showed Sắp có and could not be opened. No public publication or curriculum approval changes were made.
- Opened the standalone Tàu hỏa drawing guide through the topic flow and advanced across all six steps. Educational modal displayed illustrations, part labels and answer reveal controls; guide image and audio HTTP requests succeeded. Audio playback quality was not assessed.
- Eight targeted mobile suites: 56 passing tests. TypeScript typecheck passed after restoring the pre-existing dependency junction.
- Video testing excluded as requested. Commands and ADB were used for this QA. Local captures are retained in local-only evidence and must not be published.

Follow-up owner approval: shared existing local FEAT-120 fish QA lesson via named Parent VIEW grant with the same Parent who receives the cat lesson. Accepted invitation on emulator. Library now shows two lessons. Opened fish slide mode and navigated every page 1–15, including observation, anatomy, safety, vocabulary and recap. Visual capture confirms anatomy illustration and colored callouts. Guide on page 9 advanced from 1/10 to 10/10 with final fish strokes, scroll and zoom modal verified. Page 10 answer reveal returned 'Cá sống dưới nước.' No clip opened. Public publication state unchanged. Captures are local-only in the initial workspace feature evidence.
