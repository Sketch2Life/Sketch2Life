# Task 28 chrome verification

The new hook and token tests failed before the migration. After the migration, 1,732 assertions passed in 157 test files. The existing GuideGallery.tsx:148 exception still gives Vitest exit 1. App TypeScript reported the four baseline diagnostics. The Vite production build passed and emitted separate CanvasStage and CanvasSlideEditor chunks.

The before/after browser comparison and viewport and portal focus checks are pending.
