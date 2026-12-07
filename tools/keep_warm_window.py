"""Keep the dev story and layers-video workers warm during the DAY44-M4 review."""

from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol

REVIEW_DATE = date(2026, 12, 12)
REVIEW_TZ = timezone(timedelta(hours=7), "Asia/Saigon")
CLAIM = Path(__file__).resolve().parents[1] / "tmp" / f"keep-warm-{REVIEW_DATE}.claim"
RATE_SOURCE = (
    "features/FEAT-063-system-architecture-rearchitecture/evidence/K05B_TEXT_SET_RUN_20261204.md"
)
# Use the repository's higher budget rate over the listed FEAT-098 rate of USD 0.000542/s.
L40S_USD_PER_SECOND = Decimal("0.00092")
DAILY_CEILING_USD = Decimal(14)
POLL_SECONDS = 2
CLIENT_WAIT_SECONDS = 300
LANGUAGE_APP = "sketch2life-srs23-language-audio-dev"


@dataclass(frozen=True)
class Worker:
    app: str
    function: str
    idle_seconds: int
    execution_seconds: int
    gpu: bool = True


WORKERS = (
    Worker(LANGUAGE_APP, "qwen-worker", 600, 1800),
    Worker("sketch2life-srs23-flux-image-dev", "paint-video-pictures", 300, 900),
    Worker(LANGUAGE_APP, "synthesize-narration-set", 300, 600, gpu=False),
)


class WarmUpCall(Protocol):
    def get(self, *, timeout: float) -> object: ...

    def cancel(self, *, terminate_containers: bool) -> None: ...


Dispatch = Callable[[dict[str, bool]], WarmUpCall]
Resolve = Callable[[Worker, str], Dispatch]


def estimate_gpu_usd(seconds: float) -> Decimal:
    # Reserve one outstanding call's full execution and idle tail per GPU worker.
    # A queue wait itself is not charged, and no worker has more than one call in flight.
    elapsed = Decimal(str(seconds))
    return L40S_USD_PER_SECOND * sum(
        elapsed + worker.execution_seconds + worker.idle_seconds for worker in WORKERS if worker.gpu
    )


def resolve_modal(worker: Worker, environment: str) -> Dispatch:
    import modal

    function = modal.Function.from_name(worker.app, worker.function, environment_name=environment)
    return function.hydrate().spawn


def keep_warm(
    start: datetime,
    end: datetime,
    cap: Decimal,
    environment: str,
    *,
    claim: Path,
    resolve: Resolve,
    now: Callable[[], datetime],
    monotonic: Callable[[], float],
    sleep: Callable[[float], None],
) -> str:
    entered = now()
    if not start <= entered < end:
        return "Outside review window"
    if estimate_gpu_usd((end - start).total_seconds()) > cap:
        return "GPU cap refused: scheduled estimate exceeds cap"

    claim.parent.mkdir(parents=True, exist_ok=True)
    try:
        # Exclusive creation survives process failure and covers all times for this review date.
        claim.touch(exist_ok=False)
    except FileExistsError:
        return "Review window already claimed"

    started = monotonic()
    seconds_left = (end - entered).total_seconds()
    pending: dict[Worker, tuple[WarmUpCall, float]] = {}
    dispatchers: dict[Worker, Dispatch] = {}
    next_call = dict.fromkeys(WORKERS, started)

    def stop_reason() -> str | None:
        wall_now = now()
        if wall_now >= end:
            return "Review window ended"
        if wall_now < start:
            return "Outside review window"
        elapsed = monotonic() - started
        if estimate_gpu_usd(elapsed) >= cap:
            return "GPU cap reached"
        if elapsed >= seconds_left:
            return "Review window ended"
        return None

    try:
        while (reason := stop_reason()) is None:
            for worker in WORKERS:
                if reason := stop_reason():
                    return reason
                tick = monotonic()
                if worker in pending:
                    call, dispatched = pending[worker]
                    try:
                        result = call.get(timeout=0)
                    except TimeoutError:
                        if tick - dispatched >= CLIENT_WAIT_SECONDS:
                            return f"Warm-up timed out: {worker.function}"
                        continue
                    del pending[worker]
                    if not isinstance(result, dict) or result.get("warmed") is not True:
                        return f"Warm-up failed: {worker.function}"
                    next_call[worker] = tick + worker.idle_seconds // 2
                elif tick >= next_call[worker]:
                    if worker not in dispatchers:
                        dispatchers[worker] = resolve(worker, environment)
                    if reason := stop_reason():
                        return reason
                    pending[worker] = (dispatchers[worker]({"warmup": True}), monotonic())

            sleep(min(POLL_SECONDS, max(0.0, (end - now()).total_seconds())))
        return reason
    except Exception as error:  # noqa: BLE001 - fail closed on SDK and transport errors
        return f"Warm-up failed ({type(error).__name__})"
    finally:
        for call, _ in pending.values():
            try:
                call.cancel(terminate_containers=False)
            except Exception as error:  # noqa: BLE001 - provider scale-down is independent of cancellation
                print(f"Warm-up cancellation unconfirmed ({type(error).__name__})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--start", required=True, help="Owner-approved 2026-12-12 local time, HH:MM"
    )
    parser.add_argument("--minutes", required=True, type=int, choices=range(1, 91), metavar="1..90")
    parser.add_argument(
        "--live", action="store_true", help="Dispatch real warm-ups within the window"
    )
    parser.add_argument(
        "--environment", choices=("dev",), help="Explicit Modal environment for live runs"
    )
    parser.add_argument(
        "--cap-usd", type=Decimal, help="Remaining approved daily GPU budget in USD"
    )
    try:
        args = parser.parse_args(argv)
    except InvalidOperation:
        parser.error("--cap-usd must be a decimal amount")
    try:
        start_time = datetime.strptime(args.start, "%H:%M").replace(tzinfo=REVIEW_TZ).time()
    except ValueError:
        parser.error("--start must be a local time in HH:MM format")
    start = datetime.combine(REVIEW_DATE, start_time, REVIEW_TZ)
    end = start + timedelta(minutes=args.minutes)
    if end > datetime.combine(REVIEW_DATE + timedelta(days=1), datetime.min.time(), REVIEW_TZ):
        parser.error("the window must end by midnight in Asia/Saigon")
    cap = args.cap_usd
    if cap is not None and (not cap.is_finite() or not 0 < cap <= DAILY_CEILING_USD):
        parser.error("--cap-usd must be positive and at most 14 USD")
    if args.live and (cap is None or args.environment is None):
        parser.error("--live requires --cap-usd and --environment dev")

    print(f"{'Live' if args.live else 'Dry run'}: {start.isoformat()} to {end.isoformat()}")
    print(f"GPU estimate: USD {estimate_gpu_usd(args.minutes * 60):.3f} (including reserve)")
    print(f"Rate source: {RATE_SOURCE}")
    print("Workers: Qwen (L40S), FLUX/SAM painter (L40S), VieNeu narration (CPU)")
    print("Separate LTX renderer: cannot warm yet without generation; layers does not use it")
    if not args.live:
        return 0

    reason = keep_warm(
        start,
        end,
        cap,
        args.environment,
        claim=CLAIM,
        resolve=resolve_modal,
        now=lambda: datetime.now(REVIEW_TZ),
        monotonic=time.monotonic,
        sleep=time.sleep,
    )
    print(reason)
    return 0 if reason == "Review window ended" else 1


if __name__ == "__main__":
    raise SystemExit(main())
