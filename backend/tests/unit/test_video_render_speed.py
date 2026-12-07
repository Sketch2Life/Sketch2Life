from concurrent.futures import ThreadPoolExecutor

import pytest

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.story_video import modal_part_cutter


def test_cut_timeout_cancels_at_ninety_seconds(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(modal_part_cutter.time, "monotonic", lambda: now[0])

    class Call:
        cancelled = False

        def get(self, timeout):
            raise TimeoutError

        def cancel(self):
            self.cancelled = True

    call = Call()
    cutter = modal_part_cutter.ModalPartCutter(
        "sam2_box", sleep=lambda seconds: now.__setitem__(0, now[0] + seconds)
    )
    with pytest.raises(VideoPipelineError):
        cutter._wait(call)
    assert now[0] == 90.0
    assert call.cancelled
