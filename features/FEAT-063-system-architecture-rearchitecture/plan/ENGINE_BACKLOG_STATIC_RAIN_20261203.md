# Engine backlog: falling rain in the static template scenes (2026-12-03)

Status: **backlog item, not started, not approved for implementation**. This note is not a task approval entry.

## Item

Animate falling drops in the static family's template scenes that talk about falling rain. Owner direction: change the
picture, do not rewrite the sentences.

## Today

- Static scenes 2 and 3 draw the `raindrops` prop, which is a still picture high in the sky.
- The sentences say that rain falls: "Mưa rơi quanh {subject}." (scene 2) and "Những giọt nước vẫn rơi." (scene 3).
- The moving rain effect exists, but it is switched on only when the scene's setting text starts with "rain "
  (`infrastructure/story_video/layers/engine.py`, the `rain=` argument of `setting_for`). The static template scenes
  do not set it.

## Done when

- In static template scenes 2 and 3 drops visibly move downward for the whole scene, for a plant and for a house.
- No rain falls in scenes 1, 4 and 5.
- A test renders two moments of scene 2 and 3 and finds the drops moved; the safety checks of the composed frames still
  pass.

## Owner of the code

`infrastructure/story_video/**` belongs to the video session. Not done by the story writer session.
