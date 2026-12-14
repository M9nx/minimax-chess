# Written by: Mohey. Player interface shared by humans and the AI.
from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum

from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import Move, State


class Command(Enum):
    """A request that is not a move."""

    UNDO = "undo"
    RESIGN = "resign"
    QUIT = "quit"


class Player(ABC):
    """Anything that can choose a move."""

    name: str

    @abstractmethod
    def get_move(self, game: ChessGame, state: State) -> Move | Command:
        """Return the chosen Move, or a Command; never change the state."""
