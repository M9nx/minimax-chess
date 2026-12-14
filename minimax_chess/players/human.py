# Written by: Mohey. Human player that reads moves from the keyboard.
from __future__ import annotations

from collections.abc import Callable

from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import IllegalMoveError, Move, State
from minimax_chess.players.base import Command, Player

PROMPT = "Your move (e.g. g1f3, e7e8q, undo, moves, resign): "
_COMMANDS = {"undo": Command.UNDO, "resign": Command.RESIGN, "quit": Command.QUIT}


class HumanPlayer(Player):
    """A player that asks a person for a move."""

    def __init__(self, name: str = "Human",
                 input_fn: Callable[[str], str] = input,
                 output_fn: Callable[[str], None] = print) -> None:
        """Create a human player with injectable input and output."""
        self.name = name
        self._input = input_fn
        self._output = output_fn

    def get_move(self, game: ChessGame, state: State) -> Move | Command:
        """Return the Move or Command the person typed; ask again after a bad line. Quit when input ends."""
        while True:
            try:
                text = self._input(PROMPT).strip().lower()
            except EOFError:
                return Command.QUIT
            if text in _COMMANDS:
                return _COMMANDS[text]
            if text == "moves":
                legal = sorted(game.move_to_uci(m) for m in game.actions(state))
                self._output("Legal moves: " + " ".join(legal))
                continue
            try:
                return game.uci_to_move(state, text)
            except IllegalMoveError as e:
                self._output(f"Illegal move: {e.reason} Try again.")
