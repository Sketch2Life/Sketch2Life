# G4 frame PASS binding, 2026-12-04

- Defect: a final-frame PASS was reused by MP4 and grid number without matching the sampling policy or the grid sent to the checker.
- Change: extract frames and build each grid before receipt lookup; bind the policy and SHA-256 of the exact PNG in `rule_version`. Legacy unbound PASS and UNKNOWN receipts do not count for a binding. UNSAFE remains file-wide, including revoked checkers. Extraction failure blocks.
- Tests: publication gate and stored-story unit tests: 59 passed; other unit tests importing the changed modules: 35 passed. Ruff and mypy passed on both changed source files. Existing Pillow deprecation warnings appeared.
- Source-only observation: G3 asset history selects by run, asset digest and gate and does not filter rule version. G4 manifest verification similarly selects input receipts by run, digest, subject kind and gate without filtering rule version, including G3 inputs. Thus a prior policy's PASS can be reused there too; these paths were not changed or exercised for that finding.
- Limits: no database integration test, network, or live checker was run. No migration is required for the existing receipt column.
