# Proposal: detection of dotted-letter spellings in the hard rules, 2026-12-04

Feature: FEAT-063. Status: **PROPOSAL, not approved, not implemented.**

## Origin

The change for per-syllable matching of multi-word phrases also made single-word rules and abbreviations read a
plain form of dotted letters, so spellings such as `d.í.t` with another mark became blocked. The owner removed that
part from the change (2026-12-04): the approved change was a relaxation of false blocks, and this is a separate
tightening outside its scope. The plain dotted form still serves multi-word phrases, which the previous rules already
blocked.

## Proposed

Add detection of dotted-letter spellings for single-word rules and abbreviations, together with its own false-block
corpus, including at least: "v.v.", "Q.1", "TP.HCM", initials of person and place names, and common abbreviations.
No wrongful block on that corpus is accepted without an owner decision.

## Shipping

Later, together with any other rule tightening, under one `rule_version` increase, with a read-only count of the
affected runs taken at that time. For reference, the count of 2026-12-04 on the demo database was 5 runs with a
`PASS` receipt of the two hard-rule checkers at rule version 1.
