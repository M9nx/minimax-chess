# Written by: Mounir. Transposition table keyed by the Zobrist hash.
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum

from minimax_chess.core.types import Move


class Bound(IntEnum):
    EXACT = 0
    LOWER = 1  # value is a lower bound (a beta cutoff in max_value)
    UPPER = 2  # value is an upper bound (an alpha cutoff in min_value, or no move raised alpha)


@dataclass(frozen=True, slots=True)
class TTEntry:
    """One stored search result."""
    key: int
    depth: int
    value: int
    bound: Bound
    best_move: Move | None


class TranspositionTable:
    """A dict from Zobrist key to TTEntry, cleared when it reaches max_entries."""

    def __init__(self, max_entries: int = 1_000_000) -> None:
        """Create an empty table holding at most max_entries entries."""
        self._max_entries = max_entries
        self._table: dict[int, TTEntry] = {}

    def get(self, key: int) -> TTEntry | None:
        """Return the entry for key, or None."""
        return self._table.get(key)

    def store(self, key: int, depth: int, value: int, bound: Bound, best_move: Move | None) -> None:
        """Store an entry. Replace an existing one only if depth >= its depth."""
        old = self._table.get(key)
        if old is not None:
            if depth < old.depth:
                return
        elif len(self._table) >= self._max_entries:
            self._table.clear()
        self._table[key] = TTEntry(key, depth, value, bound, best_move)

    def clear(self) -> None:
        """Remove every entry."""
        self._table.clear()

    def __len__(self) -> int:
        """Return the number of entries."""
        return len(self._table)
