"""Provider-neutral ports for reviewed SVG catalog assets and guides."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True, slots=True)
class SvgSanitizationReceipt:
    source_bytes: bytes
    document: dict[str, Any]
    source_sha256: str
    canonical_sha256: str
    readiness: dict[str, Any]
    canonical_bytes: bytes
    sanitizer_version: str


class SvgCatalogPortError(RuntimeError):
    """A stable catalog failure raised by an adapter."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class SvgSample:
    """One bundled drawing ready for catalog intake, or the reason it cannot be used."""

    file_name: str
    asset_request: dict[str, Any] | None = None
    source_sha256: str = ""
    # A guide without its source binding; the binding is added once the asset exists.
    guide: dict[str, Any] | None = None
    error_code: str | None = None


@dataclass(frozen=True, slots=True)
class SvgPlatformSourceEntry:
    catalog_entry_id: str
    catalog_state: str
    has_guide: bool


class SvgSanitizerPort(Protocol):
    def sanitize(self, source: bytes) -> SvgSanitizationReceipt: ...


class SvgCatalogPort(Protocol):
    def create_asset(
        self, *, catalog_entry_id: str, scope_kind: str, organization_id: str | None,
        actor: str, metadata: dict[str, Any], sanitized: SvgSanitizationReceipt,
    ) -> dict[str, Any]: ...

    def list_parent_guides(self, *, topic_key: str | None, limit: int) -> dict[str, Any]: ...

    def list_teacher_assets(
        self, *, organization_id: str, actor: str, limit: int, offset: int = 0,
        query: str | None = None, review_state: str | None = None,
        source: str | None = None,
    ) -> dict[str, Any]: ...

    def get_asset_for_teacher(
        self, *, organization_id: str, actor: str, catalog_entry_id: str
    ) -> dict[str, Any]: ...

    def get_asset_for_platform(self, *, catalog_entry_id: str) -> dict[str, Any]: ...

    def get_asset_for_admin(self, *, catalog_entry_id: str) -> dict[str, Any]: ...

    def list_platform_assets(
        self, *, limit: int, offset: int, query: str | None,
        review_state: str | None = None, source: str | None = None,
    ) -> dict[str, Any]: ...

    def platform_source_index(self) -> dict[tuple[str, str], SvgPlatformSourceEntry]:
        """Existing platform assets keyed by topic key and source SHA-256."""
        ...

    def get_asset_record_for_teacher(
        self, *, organization_id: str, actor: str, catalog_entry_id: str
    ) -> dict[str, Any]: ...

    def get_asset_record_for_platform(self, *, catalog_entry_id: str) -> dict[str, Any]: ...

    def get_guide_revision(
        self, *, catalog_entry_id: str, guide_revision_id: str
    ) -> dict[str, Any]: ...

    def list_guide_revisions(
        self, *, organization_id: str, actor: str, catalog_entry_id: str, limit: int
    ) -> dict[str, Any]: ...

    def create_guide_revision(
        self, *, asset: dict[str, Any], actor: str, organization_id: str | None,
        guide: dict[str, Any], guide_sha256: str,
    ) -> dict[str, Any]: ...

    def record_decision(
        self, *, catalog_entry_id: str, reviewer: str, source_sha256: str,
        guide_sha256: str | None, decision: str, reason: str | None,
        pending_only: bool = False,
    ) -> None: ...

    def submit_asset(
        self, *, organization_id: str, catalog_entry_id: str, actor: str,
        source_sha256: str, guide_sha256: str | None, audience: str = "ORGANIZATION",
    ) -> dict[str, Any]: ...


__all__ = [
    "SvgCatalogPort",
    "SvgCatalogPortError",
    "SvgPlatformSourceEntry",
    "SvgSample",
    "SvgSanitizationReceipt",
    "SvgSanitizerPort",
]
