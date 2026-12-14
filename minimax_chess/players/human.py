# Written by: Mohey. Human player that reads moves from the keyboard.
from __future__ import annotations

from collections.abc import Callable

from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import Move, State
from minimax_chess.players.base import Command, Player


class HumanPlayer(Player):
    """A player that asks a person for a move."""

    def __init__(self, name: str = "Human",
                 input_fn: Callable[[str], str] = input,
                 output_fn: Callable[[str], None] = print) -> None:
        """Create a human player with injectable input and output."""
        raise NotImplementedError("task #8")

    def get_move(self, game: ChessGame, state: State) -> Move | Command:
        """Return the Move or Command the person typed."""
        raise NotImplementedError("task #8")
