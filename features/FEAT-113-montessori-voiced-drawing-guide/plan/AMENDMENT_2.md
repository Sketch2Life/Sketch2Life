# FEAT-113 amendment 2 (2026-12-15): teacher-editable guides and the clean-voice gate

## Owner words (translated, `approvals/TASK_APPROVAL.md`)

"Check the audio again, a few clips are buzzy. Also work out how a teacher can customise these SVG guides too: edit
the popup, add photos, link videos, say where to circle and when to zoom. Otherwise it is all hard-coded. Research it
and build it."

## A. Clean-voice gate (root cause, not the clips)

- Cause: VieNeu samples at random (temperature 0.8). The same sentence came out clean or buzzy (roughness 0.12 to 0.93
  on one sentence) and the pipeline kept the first take. The watermark is not installed, so it is not the cause.
- Fix in the pipeline: `tools/guide_audio_quality.py` scores a take (high-band energy in voiced frames, spectral
  flatness, clipping, abrupt start); `tools/render_guide_audio.py` renders 6 takes per clause at temperature 0.5, keeps
  the cleanest, adds 6 ms fades and a 0.95 peak ceiling. `audit` lists rough clips of any wav directory.
- First audit of 415 clips: 44 rough. They are re-rendered in place; the old files are kept beside them.
- Limit: no ear was used by me. The score is a measurement, not a listening test; the owner confirms by ear.

## B. Teacher customisation

Research (H5P Image Hotspots, ThingLink, Genially, YouTube embed parameters): authors place a hotspot on the image,
give it a title and a text popup, then attach media; video is a link, not a re-hosted file. Nobody has a standard
"zoom" control; here the zoom is the focus box plus one zoomed stop per labelled mark.

Design (my calls):

1. **Layer, never overwrite.** The built-in pack stays as released. A teacher's work is a *customisation* document
   (`sketch2life.guide-customization.v1`) per subject: per step it may replace the popup texts, the photo, the rings
   (label, note, box), the focus box, and add video links. Anything not set falls through to the built-in value.
2. **Link videos, do not host them.** YouTube and Vimeo links only, turned into a privacy-enhanced embed with start and
   end seconds (at most 15). The child app plays them in a sandboxed WebView with related videos off. No other host.
3. **Photos by upload.** JPEG or PNG, at most 2 MB, re-encoded to JPEG, with a required credit (author, licence,
   source) so provenance stays visible. Stored under an id, never replacing a built-in photo.
4. **Draft, then publish.** A customisation is `DRAFT` until the teacher publishes it. Only the published one reaches
   the Parent app. The SRS review chain (Manager, Platform Admin) is not built here; recorded as an open item.
5. **Voice for changed text.** A changed note is a new clip id. The editor lists the clips still without audio. They are
   rendered by `render_guide_audio.py --custom`, and until a wav exists the app skips that voice (it already does on 404).
6. **Storage behind a port.** A JSON-file adapter keyed by `SKETCH2LIFE_GUIDE_CUSTOM_DIR` now; a database adapter can
   replace it without touching the domain.
7. **UI.** A Teacher Web page "Chỉnh hướng dẫn vẽ": pick subject and step, drag rectangles on the photo, name them,
   write the popup note, set the focus, paste video links, preview the child's popup, save draft, publish.

Not in scope: DB table and migration, Manager/Admin approval, on-demand cloud TTS, editing the SVG strokes themselves.
