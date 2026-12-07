"""Alembic environment for independently owned core, jobs, content and AI policy.

One environment, one ``alembic_version`` table, independent module branches (``be1_core``,
``ai_jobs``, ``learning_content``, ``ai_policy``). Compare only these managed schemas;
it never reflects or drops objects in other schemas.
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from sqlalchemy import String, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from alembic import context
from sketch2life.infrastructure.activity_execution.tables import METADATA as ACTIVITY_METADATA
from sketch2life.infrastructure.activity_execution.tables import SCHEMA as ACTIVITY_SCHEMA
from sketch2life.infrastructure.ai_jobs.sql.tables import AI_JOBS_METADATA, AI_JOBS_SCHEMA
from sketch2life.infrastructure.ai_policy.accounting_tables import ACCOUNTING_METADATA
from sketch2life.infrastructure.ai_policy.activation_tables import ACTIVATION_METADATA
from sketch2life.infrastructure.ai_policy.copy_registry_tables import COPY_METADATA
from sketch2life.infrastructure.ai_policy.tables import METADATA as POLICY_METADATA
from sketch2life.infrastructure.ai_policy.tables import SCHEMA as POLICY_SCHEMA
from sketch2life.infrastructure.config.settings import get_core_database_settings
from sketch2life.infrastructure.knowledge.tables import METADATA as CHECKED_KNOWLEDGE_METADATA
from sketch2life.infrastructure.knowledge.tables import SCHEMA as CHECKED_KNOWLEDGE_SCHEMA
from sketch2life.infrastructure.knowledge_video.tables import METADATA as VIDEO_METADATA
from sketch2life.infrastructure.knowledge_video.tables import SCHEMA as VIDEO_SCHEMA
from sketch2life.infrastructure.learning_content.tables import METADATA as CONTENT_METADATA
from sketch2life.infrastructure.learning_content.tables import SCHEMA as CONTENT_SCHEMA
from sketch2life.infrastructure.lesson_library import (
    feedback_tables as _feedback_tables,  # noqa: F401
)
from sketch2life.infrastructure.lesson_library import (
    publication_tables as _publication_tables,  # noqa: F401
)
from sketch2life.infrastructure.lesson_library.tables import (
    LESSON_METADATA as LESSON_LIBRARY_METADATA,
)
from sketch2life.infrastructure.notifications.tables import METADATA as NOTIFICATIONS_METADATA
from sketch2life.infrastructure.notifications.tables import SCHEMA as NOTIFICATIONS_SCHEMA
from sketch2life.infrastructure.persistence import be1_models as _be1_models  # noqa: F401
from sketch2life.infrastructure.persistence import parent_models as _parent_models  # noqa: F401
from sketch2life.infrastructure.persistence import platform_models as _platform_models  # noqa: F401
from sketch2life.infrastructure.persistence import svg_catalog_tables  # noqa: F401
from sketch2life.infrastructure.persistence.billing_models import BillingBase
from sketch2life.infrastructure.persistence.core_models import CorePersistenceBase
from sketch2life.infrastructure.persistence.parent_models import ParentPersistenceBase
from sketch2life.infrastructure.persistence.svg_catalog_tables import METADATA as SVG_CATALOG_METADATA
from sketch2life.infrastructure.preset_automation.tables import METADATA as PRESET_METADATA
from sketch2life.infrastructure.preset_automation.tables import SCHEMA as PRESET_SCHEMA
from sketch2life.infrastructure.story_run_lite.tables import (
    CORE_METADATA as STORY_RUN_LITE_CORE_METADATA,
)
from sketch2life.infrastructure.story_run_lite.tables import (
    STORY_METADATA as STORY_RUN_LITE_METADATA,
)
from sketch2life.infrastructure.video_failure.tables import METADATA as FAILURE_METADATA
from sketch2life.infrastructure.video_failure.tables import SCHEMA as FAILURE_SCHEMA
from sketch2life.infrastructure.video_review.tables import METADATA as REVIEW_METADATA
from sketch2life.infrastructure.video_review.tables import SCHEMA as REVIEW_SCHEMA
from sketch2life.infrastructure.vision_analysis.tables import METADATA as PILOT_VISION_METADATA
from sketch2life.infrastructure.vision_analysis.tables import SCHEMA as PILOT_VISION_SCHEMA

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = [CorePersistenceBase.metadata, AI_JOBS_METADATA, CONTENT_METADATA]
target_metadata.append(BillingBase.metadata)
_MANAGED_SCHEMAS = {None, AI_JOBS_SCHEMA, CONTENT_SCHEMA}
_MANAGED_SCHEMAS.add("billing")
_MANAGED_SCHEMAS.add("parent")
target_metadata.append(LESSON_LIBRARY_METADATA)
_MANAGED_SCHEMAS.add("lesson")
target_metadata.append(POLICY_METADATA)
target_metadata.append(ACTIVATION_METADATA)
target_metadata.append(ACCOUNTING_METADATA)
target_metadata.append(COPY_METADATA)
_MANAGED_SCHEMAS.add(POLICY_SCHEMA)
target_metadata.append(VIDEO_METADATA)
_MANAGED_SCHEMAS.add(VIDEO_SCHEMA)

target_metadata.append(REVIEW_METADATA)
_MANAGED_SCHEMAS.add(REVIEW_SCHEMA)

target_metadata.append(FAILURE_METADATA)
_MANAGED_SCHEMAS.add(FAILURE_SCHEMA)

target_metadata.append(ACTIVITY_METADATA)
_MANAGED_SCHEMAS.add(ACTIVITY_SCHEMA)

target_metadata.append(PRESET_METADATA)
_MANAGED_SCHEMAS.add(PRESET_SCHEMA)

target_metadata.append(PILOT_VISION_METADATA)
_MANAGED_SCHEMAS.add(PILOT_VISION_SCHEMA)

target_metadata.append(STORY_RUN_LITE_CORE_METADATA)
target_metadata.append(STORY_RUN_LITE_METADATA)
_MANAGED_SCHEMAS.add("story")
target_metadata.append(SVG_CATALOG_METADATA)
target_metadata.append(ParentPersistenceBase.metadata)
_MANAGED_SCHEMAS.add("parent")

target_metadata.append(CHECKED_KNOWLEDGE_METADATA)  # FEAT-100
_MANAGED_SCHEMAS.add(CHECKED_KNOWLEDGE_SCHEMA)

# FEAT-066 T-8a: DDL-C part 1, the notification inbox.
target_metadata.append(NOTIFICATIONS_METADATA)
_MANAGED_SCHEMAS.add(NOTIFICATIONS_SCHEMA)


def _include_name(name: str | None, type_: str, parent_names: object) -> bool:
    if type_ == "schema":
        return name in _MANAGED_SCHEMAS
    return True


def _database_url() -> str:
    parent_value = os.environ.get("S1A_P_ALEMBIC_DATABASE_URL")
    if parent_value is not None:
        value = parent_value
    else:
        configured = get_core_database_settings().database_url
        value = configured.get_secret_value() if configured is not None else None
    if not value:
        raise RuntimeError("SKETCH2LIFE_DATABASE_URL must be provided at runtime")
    try:
        url = make_url(value)
    except Exception:
        raise RuntimeError("SKETCH2LIFE_DATABASE_URL is invalid") from None
    if url.drivername not in {"postgresql", "postgresql+psycopg"}:
        raise RuntimeError("core migrations require PostgreSQL with psycopg")
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    return url.render_as_string(hide_password=False)


def _widen_version_table() -> None:
    """Allow migration identifiers longer than Alembic's 32-char default."""

    # Alembic creates its version table metadata with String(32). This project
    # has one intentionally descriptive revision id longer than that limit.
    # Adjust the generated table metadata before Alembic emits DDL or writes a
    # version row, keeping online and offline migration output consistent.
    context.get_context()._version.c.version_num.type = String(128)  # noqa: SLF001


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_schemas=True,
        include_name=_include_name,
    )
    _widen_version_table()
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(
        _database_url(),
        poolclass=NullPool,
        hide_parameters=True,
    )
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_schemas=True,
            include_name=_include_name,
        )
        _widen_version_table()
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
