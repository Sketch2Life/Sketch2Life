# FEAT-124 Child media retention and deletion

Deleting a story run only marks it `DELETE_PENDING`; no deployed process runs the FR-C-08
purge, profile deletion (FR-C-10) stops at `DELETE_PENDING`, and media is kept without limit.
Status: IMPLEMENTED, unit-tested; live database and deploy not verified.
