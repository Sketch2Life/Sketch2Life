# FEAT-113 amendment 9: voice made on demand, voice chosen by the teacher or admin (2026-12-17)

Owner words (translated): "Can't it be that when a teacher types text the voice is inserted automatically? Let teachers and admins
choose the voice too." Engine chosen by the owner: VieNeu run by ourselves. The owner then said yes to downloading the model and the
`vieneu` pip package, into folders outside the repository.

## Design calls (mine, for the owner to correct)

1. **Clip rule unchanged.** A clip file is named by the hash of its voice and its clauses (`<clip_id>.wav`). A new sentence or a new voice
   is a new file; nothing old goes stale. The child app and the `guide-audio` route do not change.
2. **Queue.** Saving a guide or a system draft writes one small job file per clip that has no audio yet into `<audio dir>/_queue`.
   A worker process (`python -m sketch2life.workers.guide_tts_worker`) renders them one by one and writes the wav. A folder on a shared
   volume needs no broker and survives restarts. A clip that fails is moved to `_failed` and shown on the screen.
3. **Voices.** `resources/guide_voices.json` lists six: the current Hải Đăng and five others (Ngọc Huyền, Quỳnh Anh, Ngọc Trân,
   Ngọc Linh, Anh Khôi). A guide may name one (`voice_id`); else the system voice the admin set (file `_voice.json` in the custom
   store); else Hải Đăng. Three more voices of the model (Thái Sơn, Thục Đoan, Mỹ Duyên) scored rough in a first take and were left out.
4. **Screen.** A "Giọng đọc" card in the editor: voice picker, how many sentences have their voice (updates every 4 s while the worker
   works), a sentence to listen to before saving, and for an admin the system voice.
5. **Deploy.** A separate `guide-tts` container (CPU, model in a volume, same audio volume as the API) runs the worker; the API only
   writes job files. Not built or tested as a container in this amendment.

## Not covered

Container image and compose service for the worker, a cloud voice engine, speed on the deploy machine (measured here: about 1.3 s for a
two-sentence take and 4 to 6 s per clip with three takes, on this PC's CPU), phone build, commit, push, merge.
