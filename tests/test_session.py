# Written by: Mohey. Tests for GameSession, the players and the CLI, driven by scripted input.
from __future__ import annotations

import random

from minimax_chess.ai.levels import EASY
from minimax_chess.ai.search import SearchResult
from minimax_chess.app.session import GameSession, Mode, make_players
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import BLACK, START_FEN, WHITE, Move, Outcome
from minimax_chess.players.ai_player import AIPlayer
from minimax_chess.players.base import Command
from minimax_chess.players.human import HumanPlayer
from minimax_chess.ui.cli import CliView, render_board, run_cli

START_UNICODE = """\
  8 ♜ ♞ ♝ ♛ ♚ ♝ ♞ ♜
  7 ♟ ♟ ♟ ♟ ♟ ♟ ♟ ♟
  6 · · · · · · · ·
  5 · · · · · · · ·
  4 · · · · · · · ·
  3 · · · · · · · ·
  2 ♙ ♙ ♙ ♙ ♙ ♙ ♙ ♙
  1 ♖ ♘ ♗ ♕ ♔ ♗ ♘ ♖
    a b c d e f g h"""


def scripted(lines: list[str]):  # type: ignore[no-untyped-def]
    """Return an input_fn that answers from lines, then reports end of input."""
    it = iter(lines)

    def input_fn(prompt: str) -> str:
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None

    return input_fn


def play(lines: list[str], ascii_only: bool = False, verbose: bool = False) -> list[str]:
    """Run the whole CLI on scripted input and return every output line."""
    out: list[str] = []
    run_cli(ascii_only, verbose, scripted(lines), out.append)
    return out


def human_game(lines: list[str]) -> tuple[GameSession, list[str]]:
    """Return a Human vs Human session fed from lines, and its output list."""
    out: list[str] = []
    fn = scripted(lines)
    white, black = make_players(Mode.HUMAN_VS_HUMAN, EASY, WHITE, fn, out.append)
    return GameSession(ChessGame(), white, black, CliView(output_fn=out.append)), out


# ---- the CLI ---------------------------------------------------------------


def test_fools_mate_prints_checkmate() -> None:
    out = play(["3", "f2f3", "e7e5", "g2g4", "d8h4"])
    assert "Checkmate. Black wins." in out


def test_fools_mate_session_outcome() -> None:
    session, _ = human_game(["f2f3", "e7e5", "g2g4", "d8h4"])
    assert session.run() == Outcome(BLACK, "checkmate")
    assert len(session.moves) == 4 and len(session.states) == 5


def test_illegal_move_is_rejected_with_a_reason_and_the_game_continues() -> None:
    out = play(["3", "e1e3", "e2e4"])
    illegal = [line for line in out if line.startswith("Illegal move:")]
    assert illegal == ["Illegal move: the king can't move from e1 to e3. Try again."]
    assert "You played e2e4." in out


def test_menus_match_the_design_page_and_bad_choices_ask_again() -> None:
    out = play(["9", "x", "1", "0", "3", "5", "1"])
    assert out[:2] == ["=== Chess AI ===", "1) Human vs AI   2) AI vs AI   3) Human vs Human"]
    assert "Level: 1) Easy  2) Medium  3) Hard" in out and "Play as: 1) White  2) Black" in out
    assert out.count("Please type 1, 2 or 3.") == 3 and out.count("Please type 1 or 2.") == 1


def test_human_vs_human_skips_the_level_and_colour_menus() -> None:
    out = play(["3", "quit"])
    assert not any(line.startswith(("Level:", "Play as:")) for line in out)


def test_black_human_sees_the_board_from_black_side() -> None:
    out = play(["1", "1", "2", "quit"])
    start = ChessGame().initial_state().board
    assert render_board(start, flip=True) in out and render_board(start) not in out


# ---- commands --------------------------------------------------------------


def test_resign_ends_the_game() -> None:
    session, out = human_game(["e2e4", "resign"])
    assert session.run() == Outcome(WHITE, "resign")
    assert "Black resigns. White wins." in out


def test_quit_stops_without_an_outcome() -> None:
    session, _ = human_game(["e2e4", "quit"])
    assert session.run() is None and len(session.moves) == 1


def test_moves_lists_the_legal_moves_and_asks_again() -> None:
    session, out = human_game(["moves", "quit"])
    session.run()
    assert out[0].startswith("Legal moves: a2a3 a2a4 b1a3") and len(out[0].split()) == 2 + 20


def test_undo_in_human_vs_human_takes_back_one_ply() -> None:
    session, _ = human_game(["e2e4", "e7e5", "undo", "quit"])
    session.run()
    assert len(session.states) == 2 and len(session.moves) == 1 and session.state.turn is BLACK


def test_undo_with_nothing_to_undo_says_so() -> None:
    session, out = human_game(["undo", "quit"])
    session.run()
    assert "Nothing to undo." in out and session.state == ChessGame().initial_state()


def test_undo_in_human_vs_ai_takes_back_two_plies() -> None:
    out: list[str] = []
    game = ChessGame()
    human = HumanPlayer("Human", scripted(["e2e4", "undo", "quit"]), out.append)
    ai = AIPlayer(EASY, rng=random.Random(5))
    session = GameSession(game, human, ai, CliView(output_fn=out.append))
    session.run()
    assert session.state == game.initial_state() and session.moves == [] and len(session.states) == 1
    assert out.count("You played e2e4.") == 1  # the redraw after undo does not repeat it
    assert out[-1] == START_UNICODE  # after the undo the start position is drawn again


def test_undo_when_the_ai_moved_first_cannot_go_before_the_start() -> None:
    out: list[str] = []
    human = HumanPlayer("Human", scripted(["undo", "quit"]), out.append)
    ai = AIPlayer(EASY, rng=random.Random(5))
    session = GameSession(ChessGame(), ai, human, CliView(output_fn=out.append))
    session.run()
    assert "Nothing to undo." in out and len(session.moves) == 1


# ---- AI --------------------------------------------------------------------


def test_ai_vs_ai_easy_finishes_a_game() -> None:
    out: list[str] = []
    white = AIPlayer(EASY, "AI (White)", random.Random(1))
    black = AIPlayer(EASY, "AI (Black)", random.Random(2))
    session = GameSession(ChessGame(), white, black, CliView(output_fn=out.append))
    outcome = session.run()
    assert outcome is not None and outcome == session.outcome
    assert session.game.terminal_test(session.state)
    assert any("is thinking..." in line for line in out)


def test_ai_players_never_share_a_transposition_table() -> None:
    from minimax_chess.ai.levels import HARD

    white, black = make_players(Mode.AI_VS_AI, HARD, WHITE)
    assert isinstance(white, AIPlayer) and isinstance(black, AIPlayer)
    assert white.tt is not None and white.tt is not black.tt
    assert AIPlayer(EASY).tt is None


def test_make_players_puts_the_human_on_the_chosen_side() -> None:
    white, black = make_players(Mode.HUMAN_VS_AI, EASY, BLACK)
    assert isinstance(white, AIPlayer) and isinstance(black, HumanPlayer)


def test_human_input_ending_means_quit() -> None:
    game = ChessGame()
    assert HumanPlayer(input_fn=scripted([])).get_move(game, game.initial_state()) is Command.QUIT


# ---- board and messages ------------------------------------------------------


def test_render_board_unicode_ascii_and_flipped() -> None:
    board = ChessGame(START_FEN).initial_state().board
    assert render_board(board) == START_UNICODE
    ascii_lines = render_board(board, ascii_only=True).split("\n")
    assert ascii_lines[0] == "  8 r n b q k b n r" and ascii_lines[2] == "  6 . . . . . . . ."
    flipped = render_board(board, flip=True).split("\n")
    assert flipped[0].startswith("  1 ♖ ♘ ♗ ♔ ♕") and flipped[-1] == "    h g f e d c b a"


def test_search_info_line_format() -> None:
    out: list[str] = []
    info = SearchResult(Move(52, 36), 10, 5, 18342, 1.6)
    CliView(verbose=True, output_fn=out.append).show_search_info("AI", info)
    CliView(verbose=False, output_fn=out.append).show_search_info("AI", info)
    assert out == ["AI is thinking... e7e5   (depth 5, 18,342 nodes, 1.6 s)", "AI is thinking... e7e5"]


def test_outcome_lines() -> None:
    out: list[str] = []
    view = CliView(output_fn=out.append)
    for o in (Outcome(WHITE, "checkmate"), Outcome(None, "stalemate"), Outcome(None, "fifty-move"),
              Outcome(None, "threefold"), Outcome(None, "insufficient-material"), Outcome(WHITE, "resign")):
        view.show_outcome(o)
    assert out == ["Checkmate. White wins.", "Stalemate. Draw.", "Draw by the fifty-move rule.",
                   "Draw by threefold repetition.", "Draw by insufficient material.", "Black resigns. White wins."]


def test_session_and_players_print_nothing_themselves(capsys) -> None:  # type: ignore[no-untyped-def]
    session, _ = human_game(["xx", "moves", "e2e4", "undo", "resign"])
    session.run()
    assert capsys.readouterr().out == ""
