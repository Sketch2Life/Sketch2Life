# Session drawing guide verification

- The Parent drawing session resolves the current idea and uses the same authored stroke source as the guide gallery. Published drawing layers take precedence over the bundled gallery drawing, and existing recipes remain the fallback when a gallery drawing is unavailable.
- The mobile canvas shows only the drawing paths. Each stage retains its animation and current-stroke highlight. Learning previews follow the drawing stages, with detail available from the inline card or when advancing to the next stage.
- On the Pixel 10 emulator, the cat guide showed the new gallery strokes without directional overlays. ADB verified that the learning preview and drawing shared the initial viewport, that the inline card opened the popup, and that Bước tiếp opened the popup for step 2 of 8. Tiếp tục vẽ dismissed the popup and retained step 2.
- The targeted backend SVG resolution and guide-pack suites passed all 49 tests. The mobile drawing, subject, learning path and Parent behavior suites passed all 46 tests. Images and account-dependent test artifacts are kept as local feature evidence.
