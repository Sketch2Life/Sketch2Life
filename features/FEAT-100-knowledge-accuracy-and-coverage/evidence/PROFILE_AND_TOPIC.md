# FEAT-100: off-topic drawings and the child's profile in the video (2026-11-28)

Read from the code of this branch and run offline (`profile_and_topic.py`, `.json`). Not run in the app, on Modal or on
a device. Topic = the adult's chosen topic; card = one of the three suggestion cards.

## Outside the topic

| Case | What the code does |
|---|---|
| A typed subject that is in the chosen topic | accepted |
| A typed subject that belongs to another catalog topic | refused (`OUT_OF_TOPIC`); the adult picks a card or changes topic; the topic can be skipped |
| A typed subject the catalog does not know ("con tê giác") | the language model decides; anything but `ON_TOPIC` stops the adult at this step |
| The child draws something else than the chosen topic | **not detected.** The drawing analysis is not given the topic; no worker returns `topic_compatible`, and the app reads no `TOPIC_MISMATCH`. FR-P-12 (warn, change topic or retake once) is not working |
| After that | the video is about the confirmed drawn subject, and the chosen topic is still sent to the fact and script prompts |
| No knowledge card for the subject | every subject today: facts drafted by the model (`AI_DRAFT`) |

**Fault found:** typed subjects are compared without accents, so "quả cà tím" (food) and "cái ca uống nước" (home) are
refused as the animal topic's "cá" (fish).

## The profile

A profile holds a name, an age in months and one free-text note on interests. There is no other field.

| Field | Facts | Story text | Pictures and timing |
|---|---|---|---|
| Age | number asked (5, 6, 7) and the language rule of the band | scenes (5, 6, 7), words a scene (25, 32, 32), highest number counted (5 or 10, 20, none) | scene count and length; `layers` also uses it for counting. Approved cards would filter facts by age, but none is approved |
| Interests note | **not used** | only allow-listed tags, to choose setting or comparison | only through the words the writer chose |
| Name | not sent | not sent | not used |
| Other words of the note (fears, what the child is learning) | not sent | not sent | not used |
| History, achievements | not collected for this | not used | not used |

Dislikes ("không thích côn trùng") are left out of the tags by the new filter.

## Limits

- The bee videos of FEAT-099 used **no profile**: the script was written by hand and the age fixed at 84 months.
- The new interest filter is uncommitted code; the app's images were not rebuilt since.
- The age rules were written before the reading app was deployed for the part measurements, so the `dev` worker should
  hold them; this was not checked on `dev`.
- Leave-out topics, interest chips, viewing settings and history (FEAT-099 S9) are not built.
