# Written by: Mohey. Game session: loop, modes, history and undo.
from __future__ import annotations

from collections.abc import Callable
from enum import Enum
from typing import Protocol

from minimax_chess.ai.levels import Level
from minimax_chess.ai.search import SearchResult
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import WHITE, Color, Move, Outcome, State
from minimax_chess.players.ai_player import AIPlayer
from minimax_chess.players.base import Command, Player
from minimax_chess.players.human import HumanPlayer
from minimax_chess.players.stockfish_player import DEFAULT_ELO, StockfishPlayer


class Mode(Enum):
    """The ways to play: who sits on each side. AI vs Stockfish needs an external Stockfish (GUI only)."""

    HUMAN_VS_AI = 1
    AI_VS_AI = 2
    HUMAN_VS_HUMAN = 3
    AI_VS_STOCKFISH = 4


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
        self.game = game
        self.white = white
        self.black = black
        self.view = view
        self.state = state if state is not None else game.initial_state()
        self.states = [self.state]
        self.moves = []
        self.outcome = game.outcome(self.state)
        self._quit = False

    def _one_human(self) -> bool:
        """Return True when exactly one of the two players is a human (undo then takes back two plies)."""
        return isinstance(self.white, HumanPlayer) != isinstance(self.black, HumanPlayer)

    def play_turn(self) -> bool:
        """Play one ply; return False once the game is over or quit."""
        if self.outcome is not None or self._quit:
            return False
        player = self.white if self.state.turn is WHITE else self.black
        choice = player.get_move(self.game, self.state)
        if choice is Command.QUIT:
            self._quit = True
            return False
        if choice is Command.RESIGN:
            self.outcome = Outcome(self.state.turn.other(), "resign")
            self.view.show_outcome(self.outcome)
            return False
        if choice is Command.UNDO:
            if self.undo(2 if self._one_human() else 1):
                self.view.show_state(self.game, self.state, None)
            else:
                self.view.show_message("Nothing to undo.")
            return True
        self.state = self.game.result(self.state, choice)  # choice came from actions or uci_to_move
        self.states.append(self.state)
        self.moves.append(choice)
        if isinstance(player, (AIPlayer, StockfishPlayer)) and player.last_result is not None:
            self.view.show_search_info(player.name, player.last_result)
        self.view.show_state(self.game, self.state, choice)
        self.outcome = self.game.outcome(self.state)
        if self.outcome is not None:
            self.view.show_outcome(self.outcome)
        return True

    def run(self) -> Outcome | None:
        """Play until the game ends and return its Outcome (None if quit)."""
        while self.play_turn():
            pass
        return self.outcome

    def undo(self, plies: int) -> bool:
        """Undo the given number of plies; return True if it was possible."""
        if plies < 1 or len(self.states) <= plies:
            return False
        del self.states[-plies:]
        del self.moves[-plies:]
        self.state = self.states[-1]
        return True


def make_players(mode: Mode, level: Level, human_color: Color,
                 input_fn: Callable[[str], str] = input,
                 output_fn: Callable[[str], None] = print) -> tuple[Player, Player]:
    """Return the (white, black) players for a mode (AI vs Stockfish: use make_stockfish_players)."""
    if mode is Mode.AI_VS_STOCKFISH:
        raise ValueError("AI vs Stockfish players come from make_stockfish_players")
    if mode is Mode.HUMAN_VS_HUMAN:
        return (HumanPlayer("White", input_fn, output_fn), HumanPlayer("Black", input_fn, output_fn))
    if mode is Mode.AI_VS_AI:  # two separate AIPlayers, so they never share a transposition table
        return (AIPlayer(level, "AI (White)"), AIPlayer(level, "AI (Black)"))
    human = HumanPlayer("Human", input_fn, output_fn)
    ai = AIPlayer(level, "AI")
    return (human, ai) if human_color is WHITE else (ai, human)


def make_stockfish_players(level: Level, ai_color: Color, elo: int = DEFAULT_ELO,
                           movetime_ms: int | None = None, path: str | None = None) -> tuple[Player, Player]:
    """Return the (white, black) players of AI vs Stockfish: our AI at level on ai_color, Stockfish at elo.

    Stockfish gets as long per move as the level's time cap (Hard: 2 s, as in the report's rating) unless
    movetime_ms is given. Starts the engine now, so a StockfishError (not found, cannot run) comes from here.
    The caller owns the StockfishPlayer and must close() it when the game is over or left.
    """
    ms = movetime_ms if movetime_ms is not None else int(level.time_cap * 1000)
    stockfish = StockfishPlayer(elo, ms, path=path)
    ai = AIPlayer(level, "AI")
    return (ai, stockfish) if ai_color is WHITE else (stockfish, ai)
