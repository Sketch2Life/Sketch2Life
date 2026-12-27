"""Preview packs offline. --apply needs LESSON_AUTHOR_TOKEN and LESSON_REVIEWER_TOKEN."""

import argparse
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx

from sketch2life.infrastructure.lesson_library.lesson_packs import LessonPack, load_packs

LESSONS = "/api/platform-admin/v1/lessons"


def published_hashes(client: httpx.Client, token: str) -> set[str]:
    hashes: set[str] = set()
    params = {"state": "APPROVED", "limit": "100"}
    while True:
        response = client.get(
            LESSONS, headers={"Authorization": f"Bearer {token}"}, params=params
        )
        page = response.raise_for_status().json()
        hashes.update(
            item["content_hash"] for item in page["items"]
            if item["is_published_version"] and item["visibility"] == "PUBLIC"
        )
        if not page["next_cursor"]:
            return hashes
        params["cursor"] = page["next_cursor"]


def publish(client: httpx.Client, pack: LessonPack, author: str, reviewer: str) -> None:
    digest = pack.content_hash
    headers = {"Authorization": f"Bearer {author}", "Idempotency-Key": f"create-{digest}"}
    row = client.post(
        LESSONS, headers=headers, json={"content": pack.content.stored_dict()}
    ).raise_for_status().json()
    url = f"{LESSONS}/{row['lesson_id']}/actions"
    version = row["version_id"]
    for action, token in (("submit", author), ("approve", reviewer), ("publish", reviewer)):
        if row["content_hash"] != digest or row["version_id"] != version:
            raise ValueError("unexpected version")
        payload: dict[str, Any] = {
            "action": action, "version_id": version, "content_hash": digest,
        }
        if action == "publish":
            payload["review_id"] = row["review_id"]
        headers = {
            "Authorization": f"Bearer {token}",
            "Idempotency-Key": f"{action}-{digest}",
            "If-Match": f'"{row["revision"]}"',
        }
        row = client.post(url, headers=headers, json=payload).raise_for_status().json()
    if not row["is_published_version"] or row["content_hash"] != digest:
        raise ValueError("publication not confirmed")


def main(
    argv: Sequence[str] | None = None, *, transport: httpx.BaseTransport | None = None
) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "src/sketch2life/resources/lesson_packs",
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--base-url", help="HTTPS platform API origin")
    args = parser.parse_args(argv)
    ready = []
    for pack in load_packs(args.directory).values():
        if pack.review.status != "APPROVED":
            print(f"{pack.pack_key}: skip DRAFT")
        elif args.apply:
            ready.append(pack)
        else:
            print(f"{pack.pack_key}: would create unless already published")
    if not ready:
        return
    author = os.getenv("LESSON_AUTHOR_TOKEN", "").strip()
    reviewer = os.getenv("LESSON_REVIEWER_TOKEN", "").strip()
    if not author or not reviewer or author == reviewer:
        parser.error("two distinct admin tokens required")
    if not args.base_url or not args.base_url.startswith("https://"):
        parser.error("--apply requires an HTTPS --base-url")
    try:
        with httpx.Client(base_url=args.base_url, transport=transport, timeout=30) as client:
            published = published_hashes(client, author)
            for pack in ready:
                if pack.content_hash in published:
                    print(f"{pack.pack_key}: already published")
                    continue
                publish(client, pack, author, reviewer)
                published.add(pack.content_hash)
                print(f"{pack.pack_key}: published")
    except (httpx.HTTPError, ValueError, KeyError, TypeError, httpx.InvalidURL):
        raise SystemExit("Publication failed. Check admin access and lesson state.") from None


if __name__ == "__main__":
    main()
