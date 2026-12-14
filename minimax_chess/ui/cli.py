# Written by: Mohey. Command-line menus and board printing.
from __future__ import annotations

from collections.abc import Callable

from minimax_chess.ai.levels import EASY, HARD, MEDIUM, Level
from minimax_chess.ai.search import SearchResult
from minimax_chess.app.session import GameSession, Mode, View, make_players
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import BLACK, BLACK_PIECES, EMPTY, FILES, WHITE, WHITE_PIECES, Move, Outcome, State

_UNICODE = {**dict(zip(WHITE_PIECES, "♙♘♗♖♕♔")), **dict(zip(BLACK_PIECES, "♟♞♝♜♛♚"))}
_UNICODE_EMPTY = "·"


def render_board(board: tuple[str, ...], ascii_only: bool = False, flip: bool = False) -> str:
    """Return the board as text with ranks and files, unicode pieces unless ascii_only."""
    ranks = range(8) if flip else range(7, -1, -1)  # flip=True shows Black's side at the bottom
    files = range(7, -1, -1) if flip else range(8)
    lines = []
    for r in ranks:
        cells = []
        for f in files:
            piece = board[r * 8 + f]
            if ascii_only:
                cells.append(piece)
            else:
                cells.append(_UNICODE_EMPTY if piece == EMPTY else _UNICODE[piece])
        lines.append(f"  {r + 1} " + " ".join(cells))
    lines.append("    " + " ".join(FILES[f] for f in files))
    return "\n".join(lines)


def _color_name(color: object) -> str:
    """Return 'White' or 'Black'."""
    return "White" if color == WHITE else "Black"


def outcome_text(outcome: Outcome) -> str:
    """Return the line that tells how the game ended."""
    if outcome.winner is None:
        return {
            "stalemate": "Stalemate. Draw.",
            "fifty-move": "Draw by the fifty-move rule.",
            "threefold": "Draw by threefold repetition.",
            "insufficient-material": "Draw by insufficient material.",
        }.get(outcome.reason, "Draw.")
    winner = _color_name(outcome.winner)
    if outcome.reason == "resign":
        return f"{_color_name(outcome.winner.other())} resigns. {winner} wins."
    return f"Checkmate. {winner} wins."


class CliView:
    """A View that prints to the terminal."""

    def __init__(self, ascii_only: bool = False, verbose: bool = False, flip: bool = False,
                 output_fn: Callable[[str], None] = print) -> None:
        """Create a terminal view; output_fn receives every line."""
        self.ascii_only = ascii_only
        self.verbose = verbose
        self.flip = flip
        self._output = output_fn
        self._ai_moved = False  # the AI line was just shown, so the next board needs no "You played" line
        self._notation = ChessGame()  # only used to write a move as UCI text

    def show_state(self, game: ChessGame, state: State, last_move: Move | None) -> None:
        """Print the board, then who just moved and whether the side to move is in check."""
        self._output("")
        self._output(render_board(state.board, self.ascii_only, self.flip))
        if last_move is not None and not self._ai_moved:
            self._output(f"You played {game.move_to_uci(last_move)}.")
        self._ai_moved = False
        if not game.terminal_test(state) and game.in_check(state):
            self._output("Check.")

    def show_message(self, text: str) -> None:
        """Print a message."""
        self._output(text)

    def show_search_info(self, player_name: str, info: SearchResult) -> None:
        """Print the AI's move, and with verbose also its depth, nodes and time."""
        move = self._notation.move_to_uci(info.move) if info.move is not None else "-"
        line = f"{player_name} is thinking... {move}"
        if self.verbose:
            line += f"   (depth {info.depth}, {info.nodes:,} nodes, {info.elapsed:.1f} s)"
        self._output(line)
        self._ai_moved = True

    def show_outcome(self, outcome: Outcome) -> None:
        """Print how the game ended."""
        self._output(outcome_text(outcome))


def _ask(input_fn: Callable[[str], str], output_fn: Callable[[str], None], options: int) -> int:
    """Read a menu choice from 1 to options; ask again after anything else."""
    while True:
        text = input_fn("> ").strip()
        if text.isdigit() and 1 <= int(text) <= options:
            return int(text)
        output_fn("Please type " + ", ".join(str(i) for i in range(1, options)) + f" or {options}.")


def run_cli(ascii_only: bool = False, verbose: bool = False,
            input_fn: Callable[[str], str] = input, output_fn: Callable[[str], None] = print) -> None:
    """Show the menus, build the session and play one game."""
    try:
        output_fn("=== Chess AI ===")
        output_fn("1) Human vs AI   2) AI vs AI   3) Human vs Human")
        mode = Mode(_ask(input_fn, output_fn, 3))
        levels: tuple[Level, ...] = (EASY, MEDIUM, HARD)
        level = EASY
        if mode is not Mode.HUMAN_VS_HUMAN:
            output_fn("Level: 1) Easy  2) Medium  3) Hard")
            level = levels[_ask(input_fn, output_fn, 3) - 1]
        human_color = WHITE
        if mode is Mode.HUMAN_VS_AI:
            output_fn("Play as: 1) White  2) Black")
            human_color = WHITE if _ask(input_fn, output_fn, 2) == 1 else BLACK
        game = ChessGame()
        white, black = make_players(mode, level, human_color, input_fn, output_fn)
        view: View = CliView(ascii_only, verbose, flip=mode is Mode.HUMAN_VS_AI and human_color is BLACK,
                             output_fn=output_fn)
        session = GameSession(game, white, black, view)
        view.show_state(game, session.state, None)
        session.run()
    except (EOFError, KeyboardInterrupt):
        output_fn("")
        output_fn("Goodbye.")
