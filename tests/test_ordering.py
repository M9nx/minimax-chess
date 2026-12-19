# Written by: Mohey. Tests for move ordering and the killer table.
from __future__ import annotations

import pytest

from minimax_chess.ai.ordering import KillerTable, is_capture, mvv_lva_score, order_moves
from minimax_chess.core.board import parse_square
from minimax_chess.core.fen import parse_fen
from minimax_chess.core.movegen import pseudo_legal_moves
from minimax_chess.core.types import START_FEN, Move, MoveFlag

EN_PASSANT = "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3"


def find(moves: list[Move], text: str) -> Move:
    """Return the move in moves written as UCI text (for example 'e4d5')."""
    src, dst = parse_square(text[:2]), parse_square(text[2:4])
    promo = text[4] if len(text) == 5 else None
    return next(m for m in moves if (m.from_sq, m.to_sq, m.promotion) == (src, dst, promo))


def key(m: Move) -> tuple[int, int, str, int]:
    """Return a sortable key for comparing multisets of moves."""
    return (m.from_sq, m.to_sq, m.promotion or "", int(m.flag))


@pytest.mark.parametrize(
    "flag,expected",
    [
        (MoveFlag.QUIET, False),
        (MoveFlag.DOUBLE_PUSH, False),
        (MoveFlag.CAPTURE, True),
        (MoveFlag.EN_PASSANT, True),
        (MoveFlag.CASTLE_KING, False),
        (MoveFlag.CASTLE_QUEEN, False),
        (MoveFlag.PROMOTION, False),
        (MoveFlag.PROMOTION_CAPTURE, True),
    ],
)
def test_is_capture(flag: MoveFlag, expected: bool) -> None:
    assert is_capture(Move(0, 1, None, flag)) is expected


def test_pawn_takes_queen_scores_above_queen_takes_pawn() -> None:
    s = parse_fen("4k3/8/8/3q4/4P3/8/3p4/3QK3 w - - 0 1")
    moves = pseudo_legal_moves(s)
    pxq, qxp = find(moves, "e4d5"), find(moves, "d1d2")
    assert mvv_lva_score(s, pxq) == 89 and mvv_lva_score(s, qxp) == 1
    ordered = order_moves(s, moves)
    assert ordered.index(pxq) < ordered.index(qxp)


def test_en_passant_victim_is_a_pawn() -> None:
    s = parse_fen(EN_PASSANT)
    ep = find(pseudo_legal_moves(s), "e5f6")
    assert mvv_lva_score(s, ep) == 10 * 1 - 1


def test_tt_move_comes_first_when_it_is_in_the_moves() -> None:
    s = parse_fen("4k3/8/8/3q4/4P3/8/3p4/3QK3 w - - 0 1")
    moves = pseudo_legal_moves(s)
    quiet = find(moves, "e1f1")
    assert order_moves(s, moves, tt_move=quiet)[0] == quiet
    outsider = Move(0, 63)
    assert outsider not in order_moves(s, moves, tt_move=outsider)


def test_captures_then_quiet_promotions_queen_first_then_the_rest() -> None:
    s = parse_fen("1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    moves = pseudo_legal_moves(s)
    ordered = order_moves(s, moves)
    texts = [(m.from_sq, m.to_sq, m.promotion) for m in ordered]
    a7, a8, b8 = parse_square("a7"), parse_square("a8"), parse_square("b8")
    assert texts[:4] == [(a7, b8, p) for p in "qrbn"]  # promotion captures, queen first
    assert texts[4:8] == [(a7, a8, p) for p in "qrbn"]  # quiet promotions, queen first
    assert all(m.promotion is None for m in ordered[8:])


def test_killers_follow_promotions_and_must_be_in_the_moves() -> None:
    s = parse_fen("1n2k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    moves = pseudo_legal_moves(s)
    king_moves = [m for m in moves if m.promotion is None]
    killers = KillerTable()
    killers.add(3, king_moves[-1])
    killers.add(3, Move(0, 63))  # not a legal move here: must be ignored
    ordered = order_moves(s, moves, killers=killers, ply=3)
    assert ordered[8] == king_moves[-1]
    assert Move(0, 63) not in ordered
    assert order_moves(s, moves, killers=killers, ply=4)[8] == king_moves[0]  # no killer at that ply


def test_input_list_is_unchanged_and_output_has_the_same_moves() -> None:
    s = parse_fen(START_FEN)
    moves = pseudo_legal_moves(s)
    before = list(moves)
    killers = KillerTable()
    killers.add(0, moves[5])
    ordered = order_moves(s, moves, tt_move=moves[7], killers=killers, ply=0)
    assert moves == before
    assert sorted(map(key, ordered)) == sorted(map(key, moves))
    assert ordered is not moves


def test_killer_table_keeps_two_newest_without_duplicates() -> None:
    a, b, c = Move(0, 8), Move(1, 9), Move(2, 10)
    t = KillerTable()
    assert t.get(5) == (None, None)
    t.add(5, a)
    t.add(5, b)
    assert t.get(5) == (b, a)
    t.add(5, c)
    assert t.get(5) == (c, b)
    t.add(5, b)  # a duplicate moves to the front, never appears twice
    assert t.get(5) == (b, c)
    t.add(5, b)
    assert t.get(5) == (b, c)
    assert t.get(6) == (None, None)
    t.clear()
    assert t.get(5) == (None, None)


def test_killer_table_ignores_plies_out_of_range() -> None:
    t = KillerTable(max_ply=4)
    t.add(10, Move(0, 8))
    assert t.get(10) == (None, None)
