"""Exercise the review window without importing Modal or contacting a worker."""

from datetime import datetime, timedelta
from decimal import Decimal
from itertools import pairwise

import pytest

from tools import keep_warm_window as window

START = datetime(2026, 12, 12, 9, tzinfo=window.REVIEW_TZ)
END = START + timedelta(minutes=12)


class FakeClock:
    def __init__(self):
        self.wall = START
        self.elapsed = 0.0

    def now(self):
        return self.wall

    def monotonic(self):
        return self.elapsed

    def sleep(self, seconds):
        self.wall += timedelta(seconds=seconds)
        self.elapsed += seconds


class FakeCall:
    def __init__(self, result=True):
        self.result = result
        self.cancelled = False

    def get(self, *, timeout):
        assert timeout == 0
        if self.result is None:
            raise TimeoutError
        return {"warmed": self.result}

    def cancel(self, *, terminate_containers):
        assert terminate_containers is False
        self.cancelled = True


@pytest.fixture
def review(tmp_path):
    clock = FakeClock()
    dispatches = []

    def caller(worker, environment):
        assert environment == "dev"
        dispatches.append((worker.function, clock.now()))
        return FakeCall()

    claim = tmp_path / "review.claim"

    def run(**overrides):
        call = overrides.pop("caller", caller)

        def resolve(worker, environment):
            def dispatch(payload):
                assert payload == {"warmup": True}
                return call(worker, environment)

            return dispatch

        options = {
            "claim": claim,
            "resolve": resolve,
            "now": clock.now,
            "monotonic": clock.monotonic,
            "sleep": clock.sleep,
            "cap": Decimal(14),
            "environment": "dev",
        }
        options.update(overrides)
        return window.keep_warm(START, END, **options)

    return run, clock, dispatches, claim


def test_default_dry_run_contacts_nothing(monkeypatch, capsys, review):
    _, _, _, claim = review

    def unexpected(*args):
        pytest.fail(f"Dry run called the live runner: {args}")

    monkeypatch.setattr(window, "keep_warm", unexpected)
    monkeypatch.setattr(window, "CLAIM", claim)
    assert window.main(["--start", "09:00", "--minutes", "60"]) == 0
    output = capsys.readouterr().out
    assert "2026-12-12T09:00:00+07:00 to 2026-12-12T10:00:00+07:00" in output
    assert "GPU estimate: USD 9.936" in output
    assert "cannot warm yet" in output
    assert not claim.exists()


@pytest.mark.parametrize("offset", [-1, 720])
def test_outside_window_does_nothing(review, offset):
    run, clock, dispatches, claim = review
    clock.wall = START + timedelta(seconds=offset)
    assert run() == "Outside review window"
    assert dispatches == []
    assert not claim.exists()


def test_inside_window_refreshes_and_ends_automatically(review):
    run, clock, dispatches, claim = review
    assert run() == "Review window ended"
    assert clock.now() == END
    assert claim.exists()
    assert [name for name, when in dispatches if when == START] == [
        worker.function for worker in window.WORKERS
    ]
    for worker in window.WORKERS:
        times = [when for name, when in dispatches if name == worker.function]
        assert len(times) > 1
        assert all(START <= when < END for when in times)
        for previous, current in pairwise(times):
            assert (current - previous).total_seconds() < worker.idle_seconds


def test_refuses_before_claim_if_window_exceeds_cap(review):
    run, _, dispatches, claim = review
    assert run(cap=Decimal("4.00")) == "GPU cap refused: scheduled estimate exceeds cap"
    assert dispatches == []
    assert not claim.exists()


def test_cap_stops_work_while_wall_clock_is_inside_window(review):
    run, clock, dispatches, _ = review

    def clock_steps_back(seconds):
        clock.wall += timedelta(seconds=seconds)
        clock.elapsed = (END - START).total_seconds()

    assert run(cap=window.estimate_gpu_usd(720), sleep=clock_steps_back) == "GPU cap reached"
    assert clock.now() < END
    assert len(dispatches) == len(window.WORKERS)


def test_concurrent_and_later_starts_are_refused(review):
    run, clock, _, _ = review
    attempts = []

    def start_second_instance(seconds):
        if not attempts:
            attempts.append(run())
        clock.sleep(seconds)

    assert run(sleep=start_second_instance) == "Review window ended"
    clock.wall = START + timedelta(minutes=1)
    assert attempts == ["Review window already claimed"]
    assert run() == "Review window already claimed"


@pytest.mark.parametrize("raises", [False, True])
def test_failed_call_stops_refresh_and_cancels_pending(review, raises):
    run, _, _, _ = review
    pending = FakeCall(result=None)

    def caller(worker, environment):
        if worker.function == "qwen-worker":
            return pending
        if raises:
            raise OSError
        return FakeCall(result=False)

    assert run(caller=caller).startswith("Warm-up failed")
    assert pending.cancelled


def test_window_end_cancels_calls_still_queued(review):
    run, clock, _, _ = review
    clock.wall = END - timedelta(seconds=10)
    pending = FakeCall(result=None)
    assert run(caller=lambda worker, environment: pending) == "Review window ended"
    assert pending.cancelled


def test_lookup_that_crosses_window_end_never_dispatches(review):
    run, clock, _, _ = review

    def resolve(worker, environment):
        clock.wall = END
        return lambda payload: pytest.fail(f"Unexpected dispatch: {payload}")

    assert run(resolve=resolve) == "Review window ended"


@pytest.mark.parametrize("options", [[], ["--cap-usd", "14"], ["--environment", "dev"]])
def test_live_requires_environment_and_cap(options):
    with pytest.raises(SystemExit) as error:
        window.main(["--start", "09:00", "--minutes", "90", "--live", *options])
    assert error.value.code == 2
