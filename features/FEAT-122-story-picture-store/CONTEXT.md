# FEAT-122 — Story picture store

Generated story pictures are paid for. Until now they were cached only on a local folder
(`story_video_saved_pictures`, local/test only), so a deployed worker paid again on every video
redo, and places painted at runtime were lost with the container.

## Facts checked in the repository

- SRS BR-26/BR-40: cancel or delete of a run deletes its drawing and linked content.
- SRS BR-39: at 168 hours an idle run is closed (`COMPLETED` or `ABANDONED`) and its content is
  **kept**. There is no existing 7-day media deletion job.
- The run purge already sweeps every object under `parent/<run_id>/` that has no metadata row.
- Prompts for places and props are built from codes and carry no child image.
