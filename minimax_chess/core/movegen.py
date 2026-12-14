# Written by: Mounir. Pseudo-legal move generation and move application.
from __future__ import annotations

from minimax_chess.core.types import Move, State


def pseudo_legal_moves(state: State) -> list[Move]:
    """Return every pseudo-legal move for the side to move."""
    raise NotImplementedError("task #2")


def pseudo_legal_captures(state: State) -> list[Move]:
    """Return the pseudo-legal captures and promotions for the side to move."""
    raise NotImplementedError("task #2")


def apply_move(state: State, move: Move) -> State:
    """Return the new State after a move, with no legality check."""
    raise NotImplementedError("task #2")
