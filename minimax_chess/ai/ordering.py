# Written by: Yahia. Move ordering: MVV-LVA, killer moves, TT move first.
from __future__ import annotations

from minimax_chess.core.types import Move, State


class KillerTable:
    """Remembers the 2 latest quiet killer moves per ply."""

    def __init__(self, max_ply: int = 64) -> None:
        """Create an empty table for plies 0..max_ply-1."""
        raise NotImplementedError("task #3")

    def add(self, ply: int, move: Move) -> None:
        """Store a quiet killer for ply, keeping the 2 latest."""
        raise NotImplementedError("task #3")

    def get(self, ply: int) -> tuple[Move | None, Move | None]:
        """Return the two killers stored for ply."""
        raise NotImplementedError("task #3")

    def clear(self) -> None:
        """Forget every killer."""
        raise NotImplementedError("task #3")


def is_capture(move: Move) -> bool:
    """Return True if the move captures a piece (including en passant)."""
    raise NotImplementedError("task #3")


def mvv_lva_score(state: State, move: Move) -> int:
    """Return the most-valuable-victim, least-valuable-attacker score of a move."""
    raise NotImplementedError("task #3")


def order_moves(state: State, moves: list[Move], tt_move: Move | None = None,
                killers: KillerTable | None = None, ply: int = 0) -> list[Move]:
    """Return the moves sorted best-first."""
    raise NotImplementedError("task #3")
