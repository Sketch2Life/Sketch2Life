# Task 30 drag verification

Automated checks cover pointer-to-stage geometry at 10%, 100% and 400%, screen-pixel snapping, size caps, slot detection, and a DOM drop with one canvas update. Escape and outside release cancel the tested drag. The Teacher/shared run passed 1,745 assertions with the known GuideGallery exception. App TypeScript reports the four baseline diagnostics.

The stage preview uses an SVG overlay updated directly during pointer movement. The D5 recommendation removes the placeholder rectangle and its label in the same update. Full browser zoom/pan, touch, slot undo, filmstrip drop, and rejection checks remain.
