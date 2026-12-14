# Written by: Mohey. Game session: loop, modes, history and undo.
from __future__ import annotations

from collections.abc import Callable
from enum import Enum
from typing import Protocol

from minimax_chess.ai.levels import Level
from minimax_chess.ai.search import SearchResult
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import Color, Move, Outcome, State
from minimax_chess.players.base import Player


class Mode(Enum):
    HUMAN_VS_AI = 1
    AI_VS_AI = 2
    HUMAN_VS_HUMAN = 3


class View(Protocol):
    """What a front end must provide."""

    def show_state(self, game: ChessGame, state: State, last_move: Move | None) -> None:
        """Draw the position."""
        ...

    def show_message(self, text: str) -> None:
        """Show a message to the user."""
        ...

    def show_search_info(self, player_name: str, info: SearchResult) -> None:
        """Show what the AI searched."""
        ...

    def show_outcome(self, outcome: Outcome) -> None:
        """Show how the game ended."""
        ...


class GameSession:
    """Runs one game between two players."""

    state: State
    states: list[State]      # undo stack, states[0] is the start
    moves: list[Move]
    outcome: Outcome | None

    def __init__(self, game: ChessGame, white: Player, black: Player, view: View,
                 state: State | None = None) -> None:
        """Create a session, starting from state or the game's initial state."""
        raise NotImplementedError("task #8")

    def play_turn(self) -> bool:
        """Play one ply; return False once the game is over or quit."""
        raise NotImplementedError("task #8")

    def run(self) -> Outcome | None:
        """Play until the game ends and return its Outcome (None if quit)."""
        raise NotImplementedError("task #8")

    def undo(self, plies: int) -> bool:
        """Undo the given number of plies; return True if it was possible."""
        raise NotImplementedError("task #8")


def make_players(mode: Mode, level: Level, human_color: Color,
                 input_fn: Callable[[str], str] = input,
                 output_fn: Callable[[str], None] = print) -> tuple[Player, Player]:
    """Return the (white, black) players for a mode."""
    raise NotImplementedError("task #8")
