# Written by: Yahia. Tests for the transposition table.
from __future__ import annotations

from minimax_chess.ai.tt import Bound, TranspositionTable, TTEntry
from minimax_chess.core.types import Move


def test_missing_key_returns_none() -> None:
    assert TranspositionTable().get(123) is None


def test_store_and_get_round_trip() -> None:
    t = TranspositionTable()
    move = Move(12, 28)
    t.store(7, 4, 35, Bound.LOWER, move)
    assert t.get(7) == TTEntry(7, 4, 35, Bound.LOWER, move)
    assert len(t) == 1


def test_a_shallower_entry_does_not_replace_a_deeper_one() -> None:
    t = TranspositionTable()
    t.store(7, 5, 10, Bound.EXACT, None)
    t.store(7, 3, 99, Bound.UPPER, None)
    entry = t.get(7)
    assert entry is not None and (entry.depth, entry.value) == (5, 10)


def test_an_equal_or_deeper_entry_replaces() -> None:
    t = TranspositionTable()
    t.store(7, 3, 10, Bound.EXACT, None)
    t.store(7, 3, 20, Bound.LOWER, None)
    assert t.get(7).value == 20  # type: ignore[union-attr]
    t.store(7, 6, 30, Bound.UPPER, None)
    entry = t.get(7)
    assert entry is not None and (entry.depth, entry.value, entry.bound) == (6, 30, Bound.UPPER)
    assert len(t) == 1


def test_clear_and_len() -> None:
    t = TranspositionTable()
    for k in range(5):
        t.store(k, 1, 0, Bound.EXACT, None)
    assert len(t) == 5
    t.clear()
    assert len(t) == 0 and t.get(0) is None


def test_never_grows_past_max_entries() -> None:
    t = TranspositionTable(max_entries=10)
    for k in range(1000):
        t.store(k, 1, k, Bound.EXACT, None)
        assert len(t) <= 10
    assert t.get(999) is not None  # the newest entry is always kept


def test_bound_values() -> None:
    assert (Bound.EXACT, Bound.LOWER, Bound.UPPER) == (0, 1, 2)
