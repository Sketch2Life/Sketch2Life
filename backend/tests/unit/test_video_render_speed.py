import pytest

from sketch2life.application.video_pipeline.ports import VideoPipelineError
from sketch2life.infrastructure.story_video import modal_part_cutter


@pytest.mark.parametrize(("options", "deadline"), [({}, 240.0), ({"timeout_seconds": 90.0}, 90.0)])
def test_cut_timeout_cancels_at_deadline(monkeypatch, options, deadline):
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
        "sam2_box", sleep=lambda seconds: now.__setitem__(0, now[0] + seconds), **options
    )
    with pytest.raises(VideoPipelineError):
        cutter._wait(call)
    assert now[0] == deadline
    assert call.cancelled
