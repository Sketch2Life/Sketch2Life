# Plan

1. The deployed sweep worker runs the existing FR-C-08 lifecycle purge.
2. A finished run older than the retention window (default 30 days, configurable, 0 = off) is
   deleted through the same lifecycle.
3. Profile deletion deletes every run of the profile, then removes the profile content.
4. The Parent app states the retention window.

## Acceptance criteria

- After a Parent deletes a run, one sweep removes its objects and content without a manual tool.
- A run finished more than 30 days ago is deleted; a younger or unfinished run is kept.
- A deleted profile leaves no child name, notes, drawing or video.
- Billing and quota records are kept.
- Unit tests cover each rule.
