# Open item: version-aware decision IDs before the first policy version bump, 2026-12-04

Feature: FEAT-063. Status: **OPEN.** Required by the project owner's approval of the old-policy PASS fix.

Before any receipt policy version is raised from `1`, the G0, G1 and G2 decision IDs must include the policy
version (or a new attempt identity). Today they are deterministic without it, so a new receipt with different
fields would conflict with the append-only store (`append_once`).

Related limit: a receipt stamped with exactly the current rule ID, version and hash format stays eligible. Whether
an older deployment used different rules under the same version `1` cannot be shown from source.
