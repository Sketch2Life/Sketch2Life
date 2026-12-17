# Amendment 9: voice on demand, voice choice (2026-12-17)

## What exists
- `domain/guide_voices.py`, `resources/guide_voices.json` (6 voices), `infrastructure/tts/guide_clip_queue.py` (folder queue),
  `infrastructure/tts/audio_quality.py` (copy of the roughness scorer), `workers/guide_tts_worker.py` (VieNeu, CPU, best of 3 takes).
- Routes in `guide_custom.py`: `GET /voices`, `PUT /voices/default` (admin), `POST /voices/preview`, `GET /voices/status`; saving a
  guide or a system draft queues the clips it lacks; the workspace carries `voice` (chosen voice, voices, audio counts).
  The "missing audio" count now includes the system's own clips (before, clips equal to the built-in ones were skipped).
- Web: `GuideVoicePanel.tsx` (picker, progress, listen, admin system voice) inside the editor.

## Result
- Worker rendered the 114 clips missing after the lesson rewrite of amendment 8: 230 of 230 clips of the 15 subjects now exist, 0 failed,
  0 rough by `measure`, length 3.0 to 7.6 s. Measured by the scorer, not listened to by a person.
- Tests: backend 108 pass (5 new in `test_guide_voice.py`), web 38 pass (4 new), `tsc` clean.
- Voices tried: Hải Đăng, Ngọc Huyền, Quỳnh Anh, Ngọc Trân, Ngọc Linh, Anh Khôi kept; Thái Sơn (0.64), Thục Đoan (0.40), Mỹ Duyên (0.21) scored rough
  on a single take and were left out. The five new voices were only scored, nobody listened to them.

## Browser check (teacher, built-in browser, http://localhost:5173)
- The "Giọng đọc" card shows the six voices, "Đủ giọng đọc: 18/18 câu" for a cat copy, the listen button and the help line.
- First save with another voice FAILED: the API container mounts the audio folder read-only, so writing the job file raised
  `Read-only file system` and the page said "Dịch vụ trả về dữ liệu không hợp lệ". Root cause was the mount, not the code.
  Fix (local `compose.override.yaml`, not committed): a second read-write mount for `_queue` only; clips stay read-only for the API.
  The API image was rebuilt (`docker compose build api`) and the container recreated, so the earlier `docker cp` hot-patches are gone and the code is in the image.
- After that: choose Ngọc Huyền, Lưu → "Đang tạo giọng: 0/18 … 6/18 …" → "Đủ giọng đọc: 18/18 câu" in about 90 s with the worker running;
  "Nghe thử bằng giọng Ngọc Huyền" made the sample and called play on a blob audio. The test copy was then deleted; "Chó (bản sửa)" untouched.
- Not checked: the admin view (system voice select, `PUT /voices/default`) was covered by backend tests only; no one listened to the audio.

## Not done
Container image and compose service for the worker (it runs from a terminal here); the other five voices have no clips for the system guides until an admin picks one.
Deploy shape: container `guide-tts` with `python -m sketch2life.workers.guide_tts_worker`, env `SKETCH2LIFE_GUIDE_AUDIO_DIR` (the same volume as the
API) and `SKETCH2LIFE_TTS_MODELS` (a volume holding `vieneu/` and `codec/`), pip `vieneu` with `tokenizers` below 0.23 (1.0.0 breaks it).
