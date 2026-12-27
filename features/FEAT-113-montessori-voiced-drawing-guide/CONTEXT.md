# FEAT-113: Montessori-grounded, voiced drawing guides (animals, vehicles, professions)

- **Status:** DRAFT (plan written 2026-12-13, not approved).
- **Owner:** project owner.
- **Opened:** 2026-12-13, from the owner's chat.
- **Branch:** `feature/feat113-montessori-voiced-drawing-guide`.
- **Goal:** each drawing-guide step teaches (what the part is, what it does, daily-life link) and is read aloud;
  the Parent topic choice is reduced to animals, vehicles and professions.
- **Plan:** `plan/PLAN.md`.
- **SRS:** FEAT-063 v2.7-draft §6.2.1, BR-42, BR-46, FR-P-11, FR-AI-14, FR-AI-15, AC-44. Per the repository rule,
  requirements missing from the SRS are not imported from older records; open points are in the plan.
- **Dependencies:** FEAT-097 (recipes), FEAT-099 (one guide for all ages), FEAT-100/101 (knowledge cards), the VieNeu
  TTS worker in `deployment/modal/srs_v23/language_audio_app.py`.
- **Owner inputs (chat, 2026-12-13):** check the current branch, branch off it, use the local `.env`; redo the SVG
  guides so each stroke carries knowledge and a TTS reading; only three topics (animals, vehicles, professions);
  base it on Montessori; very detailed and tied to daily life; plan this one thing first. Picture supplied: 15
  crayon-style subjects (cat, dog, chicken, fish, elephant; car, bicycle, sailboat, train, airplane; doctor,
  teacher, chef, firefighter, police officer).
- **Non-goals:** Teacher flow, video quota, AI-written guides, other 15 catalog topics (hidden, not deleted).
- **Risks:** see plan section 11.
