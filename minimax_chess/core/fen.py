# Written by: Mounir. FEN parsing and printing.
from __future__ import annotations

from minimax_chess.core.types import State


def parse_fen(fen: str) -> State:
    """Return the State for a FEN string; raise ValueError with a reason on a bad FEN."""
    raise NotImplementedError("task #2")


def to_fen(state: State) -> str:
    """Return the FEN string for a State."""
    raise NotImplementedError("task #2")
