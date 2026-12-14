# Written by: Mostafa. Static evaluation in centipawns.
from __future__ import annotations

from minimax_chess.core.types import Color, State


def evaluate(state: State, player: Color) -> int:
    """Return the score in centipawns, positive is good for player."""
    raise NotImplementedError("task #5")


def game_phase(state: State) -> int:
    """Return the game phase from 0 (bare kings) to 24 (all pieces)."""
    raise NotImplementedError("task #5")
