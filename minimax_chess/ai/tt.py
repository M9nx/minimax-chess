# Written by: Yahia. Transposition table.
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from minimax_chess.core.types import Move


class Bound(IntEnum):
    EXACT = 0
    LOWER = 1
    UPPER = 2


@dataclass(frozen=True, slots=True)
class TTEntry:
    """One stored search result."""
    key: int
    depth: int
    value: int
    bound: Bound
    best_move: Move | None


class TranspositionTable:
    """A bounded hash table from position hash to TTEntry."""

    def __init__(self, max_entries: int = 1_000_000) -> None:
        """Create an empty table holding at most max_entries entries."""
        raise NotImplementedError("task #4")

    def get(self, key: int) -> TTEntry | None:
        """Return the entry for key, or None."""
        raise NotImplementedError("task #4")

    def store(self, key: int, depth: int, value: int, bound: Bound, best_move: Move | None) -> None:
        """Store a search result under key."""
        raise NotImplementedError("task #4")

    def clear(self) -> None:
        """Remove every entry."""
        raise NotImplementedError("task #4")

    def __len__(self) -> int:
        """Return the number of stored entries."""
        raise NotImplementedError("task #4")
