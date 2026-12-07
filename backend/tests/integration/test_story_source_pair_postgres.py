"""Stage S5 (story-source storage addendum) on PostgreSQL: the source pair is stored with the
revision, survives a read and a confirmation without changing the hash, reaches no client and leaves
with the run.

Runs only against a disposable ``frc08_v3_t2d*be1_acceptance`` database (see the module that owns
the fixture and the helpers). Without ``BE1_TEST_DATABASE_URL`` it is skipped (NOT_RUN).
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import select

from sketch2life.application.services.story_output import normalize_story_output
from sketch2life.domain.learning_script import SOURCE_KEYS
from sketch2life.infrastructure.persistence.parent_story_repository import (
    SqlParentStoryRunRepository,
)
from sketch2life.infrastructure.persistence.story_lifecycle_store import SqlStoryLifecycleStore
from sketch2life.infrastructure.story_run_lite import tables as story_tables
from tests.integration.parent_activity_fixture import append_activity_selection
from tests.integration.test_parent_story_rewrites_postgres import (  # noqa: F401
    SUBJECT,
    RewriteApi,
    api,
    cancel,
    headers,
    principal_of,
    seed_run,
    subject_route,
)
from tests.unit.test_story_output import valid_story

PAIR = {"script_source": "TEMPLATE", "scene_sources": ["TEMPLATE"] * 5}


def _learning() -> dict[str, object]:
    fact = {"id": "what", "kind": "WHAT_IT_IS", "part": None, "text": "Rồng có cánh.",
            "key_terms": ["cánh"]}
    scenes = [{"scene_index": index, "key_term": "rồng"} for index in range(1, 6)]
    return {"fact_source": "OBSERVATION", "facts": [fact], "scenes": scenes, **PAIR}


def _revisions(api: RewriteApi, run_id: str) -> list[object]:  # noqa: F811
    table = story_tables.story_revisions
    with api.sessions()() as db:
        return list(db.execute(select(table).where(table.c.run_id == run_id)).mappings())


def test_the_pair_is_stored_hidden_confirmed_unchanged_and_deleted(api: RewriteApi) -> None:  # noqa: F811
    owner = api.parent
    run_id = seed_run(api, owner).run_id
    assert subject_route(api, owner, run_id).status_code == 202
    with api.sessions().begin() as db:
        append_activity_selection(
            db, principal_of(owner), run_id, key=uuid4().hex, selection_no=1,
            created_at=datetime.now(UTC),
        )
    with api.sessions()() as db:
        repository = SqlParentStoryRunRepository(db)
        reservation = repository.reserve_story_revision(
            principal=principal_of(owner), run_id=run_id, expected_understanding_revision=1,
            rewrite_instruction=None, idempotency_key=uuid4().hex,
            story_revision_id=str(uuid4()), model_id="synthetic-model", model_revision="1",
            prompt_version="synthetic-prompt",
        )
        story, digest = normalize_story_output(valid_story(), confirmed_subject=SUBJECT)
        repository.complete_story_revision(
            safety_checker="story_safety_v2",
            reservation=reservation, principal=principal_of(owner), story=story,
            story_sha256=digest, provider_call_id="call", model_id="synthetic-model",
            model_revision="1", learning=_learning(),
        )

    (stored,) = _revisions(api, run_id)
    assert {key: stored["story_content"]["learning"][key] for key in SOURCE_KEYS} == PAIR
    assert stored["story_sha256"] == digest

    read = api.client.get(f"/v1/story-runs/{run_id}", headers=headers(owner))
    assert read.status_code == 200
    assert not [key for key in SOURCE_KEYS if key in read.text]

    with api.sessions()() as db:
        view = SqlParentStoryRunRepository(db).confirm_story_revision(
            principal=principal_of(owner), run_id=run_id, expected_revision=1,
            expected_story_sha256=digest, idempotency_key=uuid4().hex,
        )
    assert view.story_sha256 == digest and view.story_status == "CONFIRMED"
    assert not set(SOURCE_KEYS) & set(view.story_content["learning"])
    (confirmed,) = _revisions(api, run_id)
    assert confirmed["story_content"] == stored["story_content"]
    assert confirmed["story_sha256"] == digest

    assert cancel(api, owner, run_id).status_code == 202
    store = SqlStoryLifecycleStore(api.sessions())
    store.purge_story_content(store.plan_story_purge(run_id))
    assert _revisions(api, run_id) == []
