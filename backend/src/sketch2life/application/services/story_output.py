"""Validate and store a generated story draft; shared by both Parent story routes (T-2d).

The legacy route ``/api/parent/v1/ai/story-runs/{id}/story-revisions`` (a synchronous Modal call)
and the SRS route ``POST /v1/story-runs/{id}/story-rewrites`` (a generator port after the 202) hand
the raw draft to ``complete_generated_story``. The checks are the ones the legacy route always ran
(the draft schema and the canonical content hash). FEAT-093 Amendment C removed the subject-specific
butterfly life-cycle check.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.parent_story_runs import (
    ParentStoryLifecycleRecord,
    ParentStoryRevisionReservation,
    ParentStoryRunError,
    ParentStoryRunRecord,
    ParentStoryRunRepositoryPort,
    TeacherStoryRunRecord,
)
from sketch2life.application.video_pipeline.planned_length import check_planned_length
from sketch2life.application.video_pipeline.story_timeline import TimelineError, check_line_text
from sketch2life.contracts.schemas.ai_story import (
    VI_SENTENCE_COMPLETE_V1,
    StoryRevisionDraftV1,
    validate_story_sentence_completeness_v1,
)
from sketch2life.domain.learning_script import (
    LearningScriptError,
    check_learning_script,
    voice_tempo_of,
)

_LOG = logging.getLogger(__name__)

STORY_OUTPUT_INVALID = "STORY_OUTPUT_INVALID"


class StoryOutputInvalid(RuntimeError):
    """The generated draft failed validation; ``code`` is the stored and reported error code."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def normalize_story_output(
    raw_story: Mapping[str, Any],
    *,
    confirmed_subject: str,
    completeness_rules: str | None = None,
) -> tuple[dict[str, Any], str]:
    """The validated draft as plain JSON and its canonical SHA-256, or ``StoryOutputInvalid``."""
    try:
        story = StoryRevisionDraftV1.model_validate(raw_story)
        if completeness_rules is not None:
            # An extra check on top of the schema's own; an unknown rule set is refused.
            if completeness_rules != VI_SENTENCE_COMPLETE_V1:
                raise ValueError("STORY_INPUT_CONTRACT_INVALID")
            validate_story_sentence_completeness_v1(story)
    except (ValidationError, ValueError) as error:
        _LOG.warning(
            "story_output_rejected step=normalize_story_output reason=%s", type(error).__name__
        )
        raise StoryOutputInvalid(STORY_OUTPUT_INVALID) from None
    normalized = story.model_dump(mode="json")
    story_hash = hashlib.sha256(
        json.dumps(
            normalized,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    return normalized, story_hash


def complete_generated_story(
    repository: ParentStoryRunRepositoryPort,
    *,
    principal: VerifiedPrincipal,
    reservation: ParentStoryRevisionReservation,
    raw_story: Mapping[str, Any],
    provider_call_id: str,
    model_id: str,
    model_revision: str,
    staging: dict[str, Any] | None = None,
    staging_issue: str | None = None,
    fact_sources: Mapping[str, Mapping[str, str]] | None = None,
    completeness_rules: str | None = None,
) -> ParentStoryRunRecord | TeacherStoryRunRecord:
    """Validate the draft and store it, or record the failure and raise ``StoryOutputInvalid``.

    ``ParentStoryRunError`` from the repository (a purged run, a store fault) propagates to the
    caller, which decides how to report it.
    """
    draft = dict(raw_story)
    answered_learning = draft.pop("_learning", None)
    safety_checker = draft.pop("_safety_checker", None)
    requested = reservation.worker_input.get("learning")
    learning: dict[str, Any] | None = None
    try:
        subject = str(reservation.worker_input["confirmed_subject"])
        normalized, story_hash = normalize_story_output(
            draft, confirmed_subject=subject, completeness_rules=completeness_rules
        )
        if requested is not None:
            step = "check_learning_script"
            try:
                learning = check_learning_script(
                    normalized, answered_learning, request=requested, subject=subject,
                    age_months=reservation.worker_input.get("child_age_months"),
                )
                if fact_sources:  # FEAT-101: the page of each looked-up fact, for the adult
                    learning["sources"] = {
                        fact["id"]: dict(fact_sources[fact["id"]])
                        for fact in learning["facts"]
                        if fact["id"] in fact_sources
                    }
                # The video speaks this text as confirmed; apply its line rules now.
                step = "check_line_text"
                for scene in normalized["scenes"]:
                    check_line_text(scene["narration"])
                # Check 1 (story plan Rev7 F): before any video request and quota use.
                step = "check_planned_length"
                check_planned_length(
                    [scene["narration"] for scene in normalized["scenes"]],
                    target_seconds=requested["scene_count"] * requested["scene_seconds"],
                    voice_tempo=voice_tempo_of(learning),
                )
            except (LearningScriptError, TimelineError) as error:
                code = error.code
                reason = (
                    code if isinstance(code, str) and re.fullmatch(r"[A-Z][A-Z0-9_]{0,63}", code)
                    else type(error).__name__
                )
                _LOG.warning("story_output_rejected step=%s reason=%s", step, reason)
                raise StoryOutputInvalid(STORY_OUTPUT_INVALID) from None
    except StoryOutputInvalid as invalid:
        repository.fail_story_revision(
            principal=principal,
            reservation=reservation,
            error_code=invalid.code,
            outcome_unknown=False,
        )
        raise
    record = repository.complete_story_revision(
        reservation=reservation,
        principal=principal,
        story=normalized,
        story_sha256=story_hash,
        provider_call_id=provider_call_id,
        model_id=model_id,
        model_revision=model_revision,
        staging=staging,
        staging_issue=staging_issue,
        learning=learning,
        safety_checker=safety_checker,
    )
    if isinstance(record, ParentStoryLifecycleRecord):
        # complete_story_revision refuses a purged run; a projection here is never served.
        raise ParentStoryRunError(409, "INVALID_STATE_TRANSITION")
    # A Teacher run's job-side completion (T-4b3a) hands back the Teacher view; the runner ignores
    # it and the Parent route never meets one (its repository has no actor).
    return record


__all__ = [
    "STORY_OUTPUT_INVALID",
    "StoryOutputInvalid",
    "complete_generated_story",
    "normalize_story_output",
]
