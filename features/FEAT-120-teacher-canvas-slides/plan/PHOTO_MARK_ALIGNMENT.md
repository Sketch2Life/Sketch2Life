# FEAT-120 photo mark alignment

Approved local correction, 2026-12-21. The owner requested a fix for the offset rings in the presentation of Buổi vẽ chú cá nhỏ.

Photo marks are percentages of the source image. The PHOTO renderer should preserve that coordinate space when the presentation caps the photo frame and centers the contained image. Use the actual loaded image dimensions for the SVG viewport, scale normalized marks into that viewport and let the browser center both with the same contain geometry.

Acceptance: a marked photo still aligns with its content in the presenter on narrow and desktop viewports. Cover a wide image whose actual ratio differs from the saved frame ratio in the slide block tests. Preserve the existing slide revision and guide assets.
