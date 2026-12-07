"""Receipt persistence is part of the caller's owning transaction."""

from typing import Protocol

from sketch2life.domain.safety_receipt import SafetyReceipt


class SafetyReceiptRepository(Protocol):
    def append_once(self, receipt: SafetyReceipt) -> None:
        """Insert once; reject a decision id reused with different data."""
        ...

    def find_by_subject(
        self, *, run_id: str, subject_kind: str, subject_sha256: str
    ) -> tuple[SafetyReceipt, ...]: ...

    def purge_run(self, *, run_id: str) -> None:
        """Lifecycle deletion only; do not use for ordinary decisions."""
        ...
