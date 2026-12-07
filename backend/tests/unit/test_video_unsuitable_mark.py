"""G5: marking a ready video unsuitable hides it at once, whatever the request cap."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from sketch2life.application.ports.identity import VerifiedPrincipal
from sketch2life.application.ports.parent_story_runs import ParentStoryRunError
from sketch2life.application.ports.story_video import (
    PlaybackGrant,
    PlaybackResolution,
    PlaybackStatus,
    PlaybackTarget,
)
from sketch2life.application.services.story_run_playback import StoryPlaybackService
from sketch2life.application.services.story_run_video import StoryVideoCommandService
from sketch2life.domain.story_video.model import (
    MAX_ACCEPTED_REQUESTS,
    UNSUITABLE_REASON_CODES,
    is_playable,
)
from sketch2life.infrastructure.story_video import repository as video_repository
from sketch2life.infrastructure.story_video.repository import SqlStoryVideoRepository

PRINCIPAL = VerifiedPrincipal("parent-1", "issuer-1", frozenset({"parent"}))
RUN_ID = "22222222-2222-4222-8222-222222222222"
GEN_ID = "33333333-3333-4333-8333-333333333333"


def test_the_reason_codes_are_the_five_owner_codes_and_nothing_else() -> None:
    assert UNSUITABLE_REASON_CODES == (
        "SCARY", "WRONG_CONTENT", "DOES_NOT_MATCH_DRAWING", "LOW_QUALITY", "OTHER",
    )


class _Recorder:
    def __init__(self) -> None:
        self.statements: list[Any] = []
        self.commits = 0
        self.rollbacks = 0

    def execute(self, statement: Any, *_a: Any, **_k: Any) -> Any:
        self.statements.append(statement)
        return SimpleNamespace(rowcount=1)

    def commit(self) -> None:
        self.commits += 1

    def rollback(self) -> None:
        self.rollbacks += 1


def _repository(monkeypatch: pytest.MonkeyPatch) -> tuple[SqlStoryVideoRepository, _Recorder, dict]:
    session = _Recorder()
    repository = SqlStoryVideoRepository(session)  # type: ignore[arg-type]
    moved: dict[str, Any] = {}
    run = {"run_id": RUN_ID, "version": 4}
    monkeypatch.setattr(repository, "_owned_run", lambda *_a, **_k: (run, None))
    monkeypatch.setattr(repository, "_command_replay", lambda *_a, **_k: None)
    monkeypatch.setattr(repository, "_refuse_read_only_class", lambda _access: None)
    monkeypatch.setattr(repository, "_require_video_ready", lambda _run, _revision: 7)
    monkeypatch.setattr(
        repository, "_current_ready_generation", lambda _run, _id: {"generation_revision": 1}
    )
    monkeypatch.setattr(repository, "_move_run", lambda *_a, **kwargs: moved.update(kwargs))
    monkeypatch.setattr(repository, "_finalize_command", lambda *_a, **_k: None)
    monkeypatch.setattr(repository, "_command_scope", lambda _p: ("PARENT_ACCOUNT", "scope"))
    # the cap must not be consulted by a mark at all
    monkeypatch.setattr(
        repository, "_accepted_count", lambda _run_id: MAX_ACCEPTED_REQUESTS,
    )
    return repository, session, moved


@pytest.mark.parametrize("reason", UNSUITABLE_REASON_CODES)
def test_a_mark_with_every_request_used_still_hides_the_video(
    monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    repository, session, moved = _repository(monkeypatch)
    result = repository.mark_unsuitable(
        principal=PRINCIPAL, run_id=RUN_ID, expected_revision=7, generation_id=GEN_ID,
        reason_code=reason, idempotency_key="key-1",
    )
    assert result.replayed is False
    (update,) = session.statements
    assert update._values["state"].value == "REJECTED_BY_ADULT"
    assert update._values["rejection_reason_code"].value == reason
    assert moved["run_state"] == "SCRIPT_REVIEW"  # the video is rejected and the run reviews again
    assert session.commits == 1 and session.rollbacks == 0


@pytest.mark.parametrize("old_code", ["QUALITY_LOW", "NOT_MATCHING_STORY", "CONTENT_CONCERN", "x"])
def test_the_service_refuses_any_code_outside_the_closed_set(old_code: str) -> None:
    service = StoryVideoCommandService(SimpleNamespace())  # type: ignore[arg-type]
    with pytest.raises(ParentStoryRunError) as refused:
        service.mark_unsuitable(
            principal=PRINCIPAL, run_id=RUN_ID, expected_revision=1, generation_id=GEN_ID,
            reason_code=old_code, idempotency_key="key-1",
        )
    assert refused.value.status_code == 400


class _Tokens:
    def issue(self, *, run_id: str, generation_id: str, actor_digest: str, projection: Any = None):
        return f"{run_id}|{generation_id}|{actor_digest}", 9_999_999_999

    def verify(self, token: str) -> PlaybackGrant:
        run_id, generation_id, actor = token.split("|")
        return PlaybackGrant(run_id, generation_id, actor, 9_999_999_999)

    def actor_binding(self, scope_ref: str) -> str:
        return f"digest-{scope_ref}"


class _Reader:
    """Playback state read the way the repository reads it: run and generation states together."""

    def __init__(self) -> None:
        self.run_state = "VIDEO_READY"
        self.generation_state = "READY"

    def resolve_playback(
        self, *, principal: VerifiedPrincipal, run_id: str, generation_id: str | None
    ) -> PlaybackResolution:
        playable = is_playable(
            run_state=self.run_state, generation_state=self.generation_state,
            technical="PASSED", consistency="PASSED", safety="PASSED", has_output=True,
            allow_completed=True,
        )
        if not playable:
            return PlaybackResolution(PlaybackStatus.NOT_PLAYABLE)
        return PlaybackResolution(
            PlaybackStatus.PLAYABLE, PlaybackTarget(run_id, GEN_ID, "scope", "key")
        )

    def mark(self) -> None:
        self.run_state, self.generation_state = "SCRIPT_REVIEW", "REJECTED_BY_ADULT"


def test_playback_is_refused_after_a_mark_even_with_a_token_already_issued() -> None:
    reader = _Reader()
    service = StoryPlaybackService(reader, _Tokens())  # type: ignore[arg-type]
    issued = service.issue(principal=PRINCIPAL, run_id=RUN_ID)
    grant = service.check_token(issued.token)
    assert service.authorize(principal=PRINCIPAL, run_id=RUN_ID, grant=grant).run_id == RUN_ID

    reader.mark()

    # the same token no longer opens the stream (uniform 404) and no new token is issued (409)
    with pytest.raises(ParentStoryRunError) as stream:
        service.authorize(principal=PRINCIPAL, run_id=RUN_ID, grant=grant)
    assert stream.value.status_code == 404
    with pytest.raises(ParentStoryRunError) as again:
        service.issue(principal=PRINCIPAL, run_id=RUN_ID)
    assert again.value.status_code == 409


def test_the_repository_playback_read_has_no_cap_dependency() -> None:
    import inspect

    source = inspect.getsource(video_repository.SqlStoryVideoRepository.resolve_playback)
    assert "MAX_ACCEPTED_REQUESTS" not in source and "_accepted_count" not in source
