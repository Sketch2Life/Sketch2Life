"""Run the dev Modal scratch purge once. Pass --apply to perform deletions."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Remove eligible entries.")
    args = parser.parse_args()

    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deployment/modal/srs_v23"))
        from scratch_purge_app import ENVIRONMENT_NAME, app, purge_scratch

        with app.run(environment_name=ENVIRONMENT_NAME):
            counts = purge_scratch.remote(dry_run=not args.apply)
    except Exception:  # noqa: BLE001 - print counts even if the provider is unavailable
        counts = {"cache_files": 0, "attempt_inputs": 0, "attempt_dirs": 0, "errors": 1}
    print(json.dumps(counts, sort_keys=True))
    return int(counts["errors"] > 0)


if __name__ == "__main__":
    raise SystemExit(main())
