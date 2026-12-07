# Story run contract changelog

## 2026-12-03 – approved change, implemented

Contracts: `ParentStoryRunResponseV1` and `TeacherStoryRunResponseV1`. The additive field
`artwork_retake_available` is a nullable boolean, defaulting to null. True means a retake is
accepted by the existing slot rule; false means both drawing slots have been used; null means
the result is not computed or the rule refuses for another reason. The approved new error code is `DRAWING_CHECK_UNKNOWN` for
a malformed drawing safety answer. No field or code is removed or renamed.

Approval plan SHA-256: `088C33B0DB7FCBD59B19523CB65209206C7C5878EFFC65B4218E8085B17DE269`.

The error code is present in the StoryRun Modal adapter. The runner preserves an earlier refusal
when a later check of the same bytes returns an unknown answer. Revision 2 approval
plan SHA-256: `F9966200C6D042D2B985DFE1AF719683D6EDF608C60193EDC831BDF471656DD5`.

Revision 3 with amendment approval plan SHA-256: `8A9FD2098462D82FDC53BE2E63675B37F0BF4148C1F29C86B8F59868E7FD7EDE`.
