# Unified studio and PHOTO marks — 2026-12-21

Checked the existing 15-slide Buổi vẽ chú cá nhỏ, draft revision 2, using the local Vite site and the running test backend.

- Before the fix, on slide 4 Thân của cá, the image contained within the center of a 294 × 148 px frame. The marking SVG formerly stretched across the full frame, resulting in elongated rings and offsets.
- After the fix, the same 768 × 768 image and SVG share the centered contain transform. Verified the rings on the fish visually on the narrow viewport and checked matching photo/SVG frame geometry at 1280 × 720. A wide-photo unit check verifies the actual image dimensions override the frame ratio for the markings.
- Reloaded the existing deck, which opened directly in the full-screen studio. Switched between the canvas cover and a block slide, used the drawing guide and notes inspector, and confirmed the filmstrip remained in the studio. At 1280 × 720 the open inspector reduced the stage to 900 px while the filmstrip retained 1280 px.
- The studio returned to the list on a clean exit. After an unsaved title change it asked before leaving. Choosing to stay retained the edit. The temporary title edit was reversed without saving.
- Opened the seeded cat lesson, which starts with a block slide, directly in the studio and presented its 16-slide READY revision from the inspector. Returned to the fish deck and left it open. Neither saved deck was changed in this pass.
- 545 slide and shared slide tests passed. Production Vite build passed. TypeScript against the web app config still reports the four previously recorded errors in shared teacher HTTP and drawing-guide files.
