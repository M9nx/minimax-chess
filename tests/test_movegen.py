# Written by: Hisham. Tests for pseudo-legal move generation and apply_move.
from __future__ import annotations

import pytest
from conftest import ZOBRIST_SKIP_REASON, load_perft_table, zobrist_is_real

from minimax_chess.core.board import parse_square
from minimax_chess.core.fen import parse_fen
from minimax_chess.core.game import ChessGame
from minimax_chess.core.movegen import apply_move, effective_ep, pseudo_legal_captures, pseudo_legal_moves
from minimax_chess.core.types import START_FEN, MoveFlag
from minimax_chess.core.zobrist import hash_position

EN_PASSANT = "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3"
PROMOTION = "8/P7/8/8/8/8/8/k6K w - - 0 1"


def test_start_position_has_20_pseudo_legal_moves() -> None:
    assert len(pseudo_legal_moves(parse_fen(START_FEN))) == 20


def test_en_passant_move_is_generated_and_removes_the_pawn() -> None:
    s = parse_fen(EN_PASSANT)
    e5, f6, f5 = parse_square("e5"), parse_square("f6"), parse_square("f5")
    ep = [m for m in pseudo_legal_moves(s) if (m.from_sq, m.to_sq) == (e5, f6)]
    assert len(ep) == 1 and ep[0].flag is MoveFlag.EN_PASSANT
    after = apply_move(s, ep[0])
    assert after.board[f5] == "." and after.board[f6] == "P" and after.board[e5] == "."


def test_promotion_gives_four_moves() -> None:
    s = parse_fen(PROMOTION)
    a7, a8 = parse_square("a7"), parse_square("a8")
    moves = [m for m in pseudo_legal_moves(s) if (m.from_sq, m.to_sq) == (a7, a8)]
    assert sorted(m.promotion or "" for m in moves) == ["b", "n", "q", "r"]
    assert all(m.flag is MoveFlag.PROMOTION for m in moves)
    assert len(pseudo_legal_captures(s)) == 4  # promotions count as captures-or-promotions


@pytest.mark.parametrize("name,fen", [(n, f) for n, f, _ in load_perft_table()])
def test_apply_move_never_changes_its_input(name: str, fen: str) -> None:
    s = parse_fen(fen)
    before = (s.board, s.turn, s.castling, s.ep_square, s.halfmove_clock, s.fullmove_number,
              s.king_squares, s.zobrist, s.history)
    for m in pseudo_legal_moves(s):
        apply_move(s, m)
    after = (s.board, s.turn, s.castling, s.ep_square, s.halfmove_clock, s.fullmove_number,
             s.king_squares, s.zobrist, s.history)
    assert before == after


@pytest.mark.skipif(not zobrist_is_real(), reason=ZOBRIST_SKIP_REASON)
@pytest.mark.parametrize("name,fen", [(n, f) for n, f, _ in load_perft_table()] + [("ep", EN_PASSANT)])
def test_incremental_hash_equals_full_hash(name: str, fen: str) -> None:
    game = ChessGame(fen)
    start = game.initial_state()
    level = [start]
    for _ in range(2):  # two plies from each position
        level = [game.result(s, a) for s in level for a in game.actions(s)]
        for s in level:
            full = hash_position(s.board, s.turn, s.castling, effective_ep(s.board, s.turn, s.ep_square))
            assert s.zobrist == full
