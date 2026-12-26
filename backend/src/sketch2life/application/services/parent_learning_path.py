"""Assemble the fixed path from explicitly approved content hashes."""

from collections.abc import Callable, Mapping
from typing import Any

from sketch2life.resources.learning_path_vi_v1 import REVISION, TOPICS


def build_path(
    packs: Mapping[str, Any], lookup: Callable[[str], tuple[str, str] | None]
) -> dict[str, Any]:
    topics = []
    for key, title, entries in TOPICS:
        lessons = []
        for order, (subject, label) in enumerate(entries, 1):
            pack_key = f"rv3.{subject}"
            pack = packs.get(pack_key)
            match = None
            if (
                pack
                and pack.topic_key == key
                and pack.order == order
                and pack.subject_id == subject
                and pack.review.status == "APPROVED"
            ):
                for digest in [pack.review.approved_sha256, *pack.review.previous_approved_sha256]:
                    if digest:
                        match = lookup(digest)
                        if match:
                            break
            lessons.append(
                dict(
                    pack_key=pack_key,
                    order=order,
                    title_vi=label,
                    subject_id=subject,
                    topic_vi=pack.content.topic if pack else None,
                    drawing_subject=pack.content.drawing_subject if pack else None,
                    lesson_id=match[0] if match else None,
                    version_id=match[1] if match else None,
                    available=match is not None,
                )
            )
        topics.append(dict(topic_key=key, title_vi=title, lessons=lessons))
    return dict(revision=REVISION, topics=topics)
