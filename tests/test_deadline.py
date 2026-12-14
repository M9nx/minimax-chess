# Written by: Yahia. Tests for the search Deadline, driven by a fake clock.
from __future__ import annotations

import pytest

from minimax_chess.ai.search import INF, MATE, Deadline, SearchResult, TimeUp


class FakeClock:
    """A clock that returns the values it is given, one per call, then keeps the last one."""

    def __init__(self, *times: float) -> None:
        self.times = list(times)

    def __call__(self) -> float:
        return self.times.pop(0) if len(self.times) > 1 else self.times[0]


def test_not_expired_before_the_deadline() -> None:
    d = Deadline(2.0, clock=FakeClock(10.0, 10.5, 11.9))
    assert not d.expired()
    assert not d.expired()


def test_expired_at_and_after_the_deadline() -> None:
    assert Deadline(2.0, clock=FakeClock(10.0, 12.0)).expired()
    assert Deadline(2.0, clock=FakeClock(10.0, 13.0)).expired()


def test_remaining_counts_down_and_goes_negative() -> None:
    d = Deadline(2.0, clock=FakeClock(10.0, 10.5, 12.0, 13.5))
    assert d.remaining() == pytest.approx(1.5)
    assert d.remaining() == pytest.approx(0.0)
    assert d.remaining() == pytest.approx(-1.5)


def test_constants_and_types() -> None:
    assert MATE == 100_000 and INF == 1_000_000 and MATE < INF
    assert issubclass(TimeUp, Exception)
    r = SearchResult(None, 0, 0, 0, 0.0)
    assert r.move is None
