"""Bounded, repeatable intake of the bundled drawings into the platform SVG catalog.

Every write goes through the catalog service. No review or approval is ever recorded here.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from sketch2life.application.ports.svg_catalog import (
    SvgCatalogPortError,
    SvgPlatformSourceEntry,
    SvgSample,
)
from sketch2life.application.services.svg_catalog import (
    SvgCatalogApplicationService,
    SvgCatalogError,
)

SAMPLE_IMPORT_ACTOR: Final = "system:drawing-recipes"
MAX_BATCH: Final = 25
_MAX_FAILED_WRITES: Final = 25


def _is_present(entry: SvgPlatformSourceEntry | None) -> bool:
    # A rejected or archived asset cannot take a guide, so it is left as it is.
    return entry is not None and (entry.has_guide or entry.catalog_state != "ACTIVE")


def _import_one(
    service: SvgCatalogApplicationService,
    sample: SvgSample,
    entry: SvgPlatformSourceEntry | None,
) -> None:
    assert sample.asset_request is not None and sample.guide is not None
    if entry is None:
        catalog_entry_id = service.create_asset(
            scope_kind="PLATFORM",
            organization_id=None,
            actor=SAMPLE_IMPORT_ACTOR,
            request=dict(sample.asset_request),
        )["catalog_entry_id"]
    else:
        catalog_entry_id = entry.catalog_entry_id
    asset = service.catalog.get_asset_for_platform(catalog_entry_id=catalog_entry_id)
    record = service.catalog.get_asset_record_for_platform(catalog_entry_id=catalog_entry_id)
    service.create_guide_revision(
        asset_response=asset,
        asset_record=record,
        actor=SAMPLE_IMPORT_ACTOR,
        organization_id=None,
        guide={
            **sample.guide,
            "source_asset_ref": asset["source_asset_ref"],
            "source_asset_version": asset["source_asset_version"],
            "source_sha256": record["source_sha256"],
        },
    )


def import_samples(
    service: SvgCatalogApplicationService, samples: Sequence[SvgSample], *, limit: int
) -> dict[str, Any]:
    """Import at most ``limit`` missing drawings.

    A failed drawing does not use up the limit, so later drawings are still reached. The batch
    ends early when storage is unavailable or too many writes fail.
    """

    if not 1 <= limit <= MAX_BATCH:
        raise SvgCatalogError(422, "INVALID_REQUEST", f"limit must be between 1 and {MAX_BATCH}")
    index = service.catalog.platform_source_index()
    failures: list[dict[str, str]] = []
    missing: list[tuple[SvgSample, SvgPlatformSourceEntry | None]] = []
    already_present = 0
    for sample in samples:
        if sample.error_code is not None or sample.asset_request is None:
            failures.append(
                {"file_name": sample.file_name, "code": sample.error_code or "RECIPE_UNREADABLE"}
            )
            continue
        entry = index.get((sample.asset_request["topic_key"], sample.source_sha256))
        if _is_present(entry):
            already_present += 1
        else:
            missing.append((sample, entry))

    imported = failed_writes = 0
    for sample, entry in missing:
        if imported >= limit or failed_writes >= _MAX_FAILED_WRITES:
            break
        try:
            _import_one(service, sample, entry)
        except (SvgCatalogError, SvgCatalogPortError) as exc:
            failures.append({"file_name": sample.file_name, "code": exc.code})
            failed_writes += 1
            if exc.status_code == 503:
                break
        else:
            imported += 1
    return {
        "contract": "SvgSampleImportReceiptV1",
        "total_recipes": len(samples),
        "imported": imported,
        "already_present": already_present,
        "remaining": len(samples) - already_present - imported,
        "failures": failures,
    }


__all__ = ["MAX_BATCH", "SAMPLE_IMPORT_ACTOR", "import_samples"]
