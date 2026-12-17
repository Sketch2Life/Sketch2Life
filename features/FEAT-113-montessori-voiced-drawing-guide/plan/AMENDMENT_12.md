# Amendment 12 - answers to challenges, spoken parts with purposes, listen-now voice

## Why (owner, translated)
Lesson content to be made with VieNeu on CPU, the API only for the teacher's listen button; the API worker path is kept for deploy.
Popup should read "more", the challenge and its answer; each spoken part should say what it is for and have a small listen button;
male Hai Dang and female Ha My; teacher types, presses play, hears it live.

## Done
- `resources/guide_packs/answers.json`: an answer for each of the 100 challenges -> `knowledge.answer_vi`, `voice.challenge`, `voice.answer` clips (430 clips in all).
- `infrastructure/tts/vieneu_cloud.py` and `POST /voices/speak` (cloud voices from `guide_voices_preview.json`, 20 per minute per teacher, nothing saved); key only from `VIENEU_API_KEY`.
- Worker: local CPU by default; `SKETCH2LIFE_TTS_ENGINE=cloud` (deploy) uses VieNeu Cloud, one take per clause, no silent voice swap.
- Web: SECTIONS with purpose lines and listen buttons, Nam/Nu live-voice switch, Phat reads core, parts, more, challenge, pause, answer. Mobile: same reading order and the text with a "show answer" button (types check only).

## Not covered
Illustration clips (meaning unclear), re-rendering the ~200 new clips, phone rebuild, commit.
## Finding
The 10 drawing steps are auto-cut stroke groups; the 7 teaching steps are parts. In the parent app both counts match. A geometric mapping was tried and dropped as noisy.
