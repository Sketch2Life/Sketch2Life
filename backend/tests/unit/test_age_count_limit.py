"""FEAT-099 S3: the worker that writes and the engine that shows a count use the same limit per age.
"""

from __future__ import annotations

from test_learning_rule_parity import _worker

from sketch2life.domain.learning_script import count_limit, largest_count


def test_backend_and_worker_agree_for_every_supported_month() -> None:
    worker = _worker()

    assert [count_limit(months) for months in range(36, 121)] == [
        worker.count_limit(m) for m in range(36, 121)
    ]
    assert (count_limit(48), count_limit(66), count_limit(90), count_limit(114)) == (
        5,
        10,
        20,
        None,
    )


def test_backend_and_worker_read_numbers_the_same_way() -> None:
    worker = _worker()
    sentences = [
        "Hươu có bốn chân.",
        "Con kiến có sáu chân.",
        "Có 12 hạt thóc.",
        "Mười một chú gà.",
        "Hai mươi bông hoa.",
        "Cả trăm hạt thóc.",
        "Quả chín rơi sau nhà.",
        "Gà Vàng đi dạo.",
        "Ba mươi lăm con cá.",
    ]

    assert [largest_count(text) for text in sentences] == [
        worker.largest_count(text) for text in sentences
    ]
    assert largest_count("Hươu có bốn chân.") == 4
