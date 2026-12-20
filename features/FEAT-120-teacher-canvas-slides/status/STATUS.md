# FEAT-120 status

- 2026-12-20: plan revision 1 APPROVED (Tasks 1-14, 16). Executing subagent-driven. Task 15 gated.
- 2026-12-21: Task 13 web check done in a real browser (harness, fake APIs): 4 defects fixed (abdbcf52, c4b38dc1, 5b30a272, 0647faf4); open items in evidence/WEB_CHECK.md.
- 2026-12-21: Task 13 review follow-up: transform-end node reset + no drag/resize while saving (558a86e1); selection-bar hint for widgets/video (7f498bc2). Known deviation recorded in PLAN.md 3.1 and IMPLEMENTATION_PLAN.md Global Constraints.
- Open question for the owner: video and learning-material widgets always draw above text, shapes and pictures (HTML overlays over the Konva stage), unlike "array order is stacking order". Accept this for v1, or follow up with a z-ordered widget layer (interleaving HTML and canvas layers) or a placement restriction (for example widgets cannot overlap other elements)?
