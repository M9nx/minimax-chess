# Written by: Hisham. Tests for check, castling, pins, draws and the ChessGame contract.
from __future__ import annotations

import chess
import pytest
from conftest import ZOBRIST_SKIP_REASON, load_perft_table, zobrist_is_real

from minimax_chess.core.board import parse_square
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import (
    BK,
    BLACK,
    BQ,
    H1,
    START_FEN,
    WHITE,
    WQ,
    IllegalMoveError,
    Move,
    MoveFlag,
    State,
)

EN_PASSANT = "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3"
PROMOTION = "8/P7/8/8/8/8/8/k6K w - - 0 1"
CHECKMATE = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
STALEMATE = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"
SAME_COLOUR_BISHOPS = "8/8/8/8/8/2b5/8/K1Bk4 w - - 0 1"
DIFFERENT_COLOUR_BISHOPS = "8/8/8/8/8/2b5/8/K1kB4 w - - 0 1"
KIWIPETE = next(fen for name, fen, _ in load_perft_table() if name == "kiwipete")


def play(game: ChessGame, state: State, moves: str) -> State:
    """Return the state after playing the space-separated UCI moves."""
    for text in moves.split():
        state = game.result(state, game.uci_to_move(state, text))
    return state



def test_en_passant_is_legal_and_removes_the_pawn() -> None:
    g = ChessGame(EN_PASSANT)
    s = g.initial_state()
    m = g.uci_to_move(s, "e5f6")
    assert m.flag is MoveFlag.EN_PASSANT and m in g.actions(s)
    assert g.result(s, m).board[parse_square("f5")] == "."


def test_promotion_gives_four_moves() -> None:
    g = ChessGame(PROMOTION)
    moves = [g.move_to_uci(a) for a in g.actions(g.initial_state()) if g.move_to_uci(a).startswith("a7a8")]
    assert sorted(moves) == ["a7a8b", "a7a8n", "a7a8q", "a7a8r"]


def test_checkmate() -> None:
    g = ChessGame(CHECKMATE)
    s = g.initial_state()
    assert chess.Board(CHECKMATE).is_checkmate()
    assert g.actions(s) == [] and g.in_check(s) and g.terminal_test(s)
    assert g.outcome(s).reason == "checkmate" and g.outcome(s).winner is BLACK
    assert g.utility(s, BLACK) == 1 and g.utility(s, WHITE) == -1


def test_stalemate() -> None:
    g = ChessGame(STALEMATE)
    s = g.initial_state()
    assert chess.Board(STALEMATE).is_stalemate()
    assert g.actions(s) == [] and not g.in_check(s) and g.terminal_test(s)
    assert g.outcome(s).reason == "stalemate"
    assert g.utility(s, WHITE) == 0 and g.utility(s, BLACK) == 0


def test_utility_refuses_a_running_game() -> None:
    g = ChessGame()
    with pytest.raises(ValueError):
        g.utility(g.initial_state(), WHITE)


def test_kiwipete_castling_rights_after_a_rook_move() -> None:
    g = ChessGame(KIWIPETE)
    s = g.initial_state()
    castles = {g.move_to_uci(a) for a in g.actions(s) if a.flag in (MoveFlag.CASTLE_KING, MoveFlag.CASTLE_QUEEN)}
    assert castles == {"e1g1", "e1c1"}
    rook_move = next(a for a in g.actions(s) if a.from_sq == H1)
    assert g.result(s, rook_move).castling == (WQ | BK | BQ)


@pytest.mark.parametrize(
    "fen,expected",
    [
        ("4k3/8/8/8/8/8/4r3/R3K2R w KQ - 0 1", set()),  # in check: no castling
        ("4k3/8/8/8/8/5r2/8/R3K2R w KQ - 0 1", {"e1c1"}),  # f1 attacked: kingside refused
        ("4k3/8/8/8/8/3r4/8/R3K2R w KQ - 0 1", {"e1g1"}),  # d1 attacked: queenside refused
        ("4k3/8/8/8/8/1r6/8/R3K2R w KQ - 0 1", {"e1g1", "e1c1"}),  # only b1 attacked: both allowed
    ],
)
def test_castling_checks(fen: str, expected: set[str]) -> None:
    g = ChessGame(fen)
    s = g.initial_state()
    found = {g.move_to_uci(a) for a in g.actions(s) if a.flag in (MoveFlag.CASTLE_KING, MoveFlag.CASTLE_QUEEN)}
    oracle = {m.uci() for m in chess.Board(fen).legal_moves if chess.Board(fen).is_castling(m)}
    assert found == expected == oracle


def test_pinned_piece_stays_on_the_pin_line() -> None:
    fen = "4r2k/8/8/8/8/8/4R3/4K3 w - - 0 1"
    g = ChessGame(fen)
    moves = [g.move_to_uci(a) for a in g.actions(g.initial_state()) if g.move_to_uci(a).startswith("e2")]
    assert moves and all(m[2] == "e" for m in moves)
    assert sorted(moves) == sorted(m.uci() for m in chess.Board(fen).legal_moves if m.uci().startswith("e2"))


def test_fifty_move_draw_at_exactly_100() -> None:
    at_99 = ChessGame("4k3/8/8/8/8/8/4P3/4K3 w - - 99 80")
    at_100 = ChessGame("4k3/8/8/8/8/8/4P3/4K3 w - - 100 80")
    assert not at_99.terminal_test(at_99.initial_state())
    s = at_100.initial_state()
    assert at_100.terminal_test(s) and at_100.outcome(s).reason == "fifty-move"
    assert chess.Board("4k3/8/8/8/8/8/4P3/4K3 w - - 100 80").is_fifty_moves()


@pytest.mark.parametrize(
    "fen,draw",
    [
        ("4k3/8/8/8/8/8/8/4K3 w - - 0 1", True),  # K vs K
        ("4k3/8/8/8/8/8/8/3BK3 w - - 0 1", True),  # K+B vs K
        ("4k3/8/8/8/8/8/8/3NK3 w - - 0 1", True),  # K+N vs K
        (SAME_COLOUR_BISHOPS, True),
        ("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1", False),  # K+P vs K
        (DIFFERENT_COLOUR_BISHOPS, False),
    ],
)
def test_insufficient_material(fen: str, draw: bool) -> None:
    g = ChessGame(fen)
    s = g.initial_state()
    assert chess.Board(fen).is_insufficient_material() is draw
    assert g.terminal_test(s) is draw
    if draw:
        assert g.outcome(s).reason == "insufficient-material"


def test_ep_square_after_e4_is_still_in_the_fen() -> None:
    g = ChessGame()
    s = play(g, g.initial_state(), "e2e4")
    assert g.to_fen(s) == "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"


@pytest.mark.skipif(not zobrist_is_real(), reason=ZOBRIST_SKIP_REASON)
def test_threefold_after_knights_shuffle_twice() -> None:
    g = ChessGame()
    s = play(g, g.initial_state(), "g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1")
    assert not g.terminal_test(s)
    s = play(g, s, "f6g8")
    assert g.terminal_test(s) and g.outcome(s).reason == "threefold"


@pytest.mark.skipif(not zobrist_is_real(), reason=ZOBRIST_SKIP_REASON)
def test_threefold_at_ply_nine_ignores_the_unusable_ep_square() -> None:
    g = ChessGame()
    s = g.initial_state()
    for ply, text in enumerate("e2e4 g8f6 b1c3 f6g8 c3b1 g8f6 b1c3 f6g8 c3b1".split(), start=1):
        s = play(g, s, text)
        assert g.terminal_test(s) is (ply == 9), f"ply {ply}"
    assert g.outcome(s).reason == "threefold"


def test_illegal_uci_raises_with_a_reason() -> None:
    g = ChessGame(START_FEN)
    s = g.initial_state()
    for text in ("e1e3", "e2e5", "e3e4", "e7e5", "zz"):
        with pytest.raises(IllegalMoveError) as info:
            g.uci_to_move(s, text)
        assert info.value.reason
    with pytest.raises(IllegalMoveError):
        g.result(s, Move(parse_square("e2"), parse_square("e4")))  # e2e4 needs the DOUBLE_PUSH flag


def test_uci_to_move_matches_actions() -> None:
    g = ChessGame(KIWIPETE)
    s = g.initial_state()
    for a in g.actions(s):
        assert g.uci_to_move(s, g.move_to_uci(a)) == a


def test_result_and_actions_do_not_mutate() -> None:
    g = ChessGame(KIWIPETE)
    s = g.initial_state()
    saved = (s.board, s.castling, s.ep_square, s.zobrist, s.history)
    acts = g.actions(s)
    for a in acts:
        g.result(s, a)
    acts.clear()
    assert (s.board, s.castling, s.ep_square, s.zobrist, s.history) == saved
    assert len(g.actions(s)) == 48
