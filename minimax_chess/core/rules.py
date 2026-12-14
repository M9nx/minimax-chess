# Written by: Mounir. Attack tests, legality, check and draw rules, game outcome.
from __future__ import annotations

from minimax_chess.core.types import Color, Move, Outcome, State


def is_attacked(board: tuple[str, ...], sq: int, by_color: Color) -> bool:
    """Return True if by_color attacks the square."""
    raise NotImplementedError("task #2")


def in_check(state: State, color: Color | None = None) -> bool:
    """Return True if color (default: side to move) is in check."""
    raise NotImplementedError("task #2")


def legal_moves(state: State) -> list[Move]:
    """Return every legal move for the side to move."""
    raise NotImplementedError("task #2")


def is_legal(state: State, move: Move) -> bool:
    """Return True if the move is legal in the state."""
    raise NotImplementedError("task #2")


def is_fifty_move_draw(state: State) -> bool:
    """Return True if the fifty-move rule applies."""
    raise NotImplementedError("task #2")


def is_threefold_repetition(state: State) -> bool:
    """Return True if the position has occurred three times."""
    raise NotImplementedError("task #2")


def is_insufficient_material(state: State) -> bool:
    """Return True if neither side can possibly give checkmate."""
    raise NotImplementedError("task #2")


def outcome(state: State) -> Outcome | None:
    """Return the Outcome of a finished game, or None while it is still going."""
    raise NotImplementedError("task #2")
