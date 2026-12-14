# Written by: Mounir. ChessGame: the course game interface (initial state, actions, result, terminal test, utility).
from __future__ import annotations

from minimax_chess.core.types import START_FEN, Color, Move, Outcome, State


class ChessGame:
    """The chess game as a search problem; the only door into the rules for upper layers."""

    def __init__(self, fen: str = START_FEN) -> None:
        """Create a game that starts from the given FEN."""
        raise NotImplementedError("task #5")

    def initial_state(self) -> State:
        """Return the starting State."""
        raise NotImplementedError("task #5")

    def player(self, s: State) -> Color:
        """Return the side to move in s."""
        raise NotImplementedError("task #5")

    def actions(self, s: State) -> list[Move]:
        """Return the legal moves in s."""
        raise NotImplementedError("task #5")

    def result(self, s: State, a: Move) -> State:
        """Return the State after move a; raise IllegalMoveError if a is not legal."""
        raise NotImplementedError("task #5")

    def terminal_test(self, s: State) -> bool:
        """Return True if the game is over in s."""
        raise NotImplementedError("task #5")

    def utility(self, s: State, p: Color) -> int:
        """Return the payoff of a terminal state s for player p."""
        raise NotImplementedError("task #5")

    def move_to_uci(self, a: Move) -> str:
        """Return the UCI text of move a, such as "e2e4"."""
        raise NotImplementedError("task #5")

    def uci_to_move(self, s: State, txt: str) -> Move:
        """Return the legal Move in s that matches UCI text; raise IllegalMoveError if none."""
        raise NotImplementedError("task #5")

    def in_check(self, s: State) -> bool:
        """Return True if the side to move in s is in check."""
        raise NotImplementedError("task #5")

    def outcome(self, s: State) -> Outcome | None:
        """Return the Outcome of s, or None while the game is still going."""
        raise NotImplementedError("task #5")

    def to_fen(self, s: State) -> str:
        """Return the FEN string for s."""
        raise NotImplementedError("task #5")
