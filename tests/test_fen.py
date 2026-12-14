# Written by: Hisham. Tests for FEN parsing and writing.
from __future__ import annotations

import chess
import pytest
from conftest import load_perft_table

from minimax_chess.core.fen import parse_fen, to_fen
from minimax_chess.core.types import START_FEN

# Small special-rule FENs from the design page.
EN_PASSANT = "rnbqkbnr/ppp1p1pp/8/3pPp2/8/8/PPPP1PPP/RNBQKBNR w KQkq f6 0 3"
PROMOTION = "8/P7/8/8/8/8/8/k6K w - - 0 1"
CHECKMATE = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
STALEMATE = "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1"
INSUFFICIENT_SAME = "8/8/8/8/8/2b5/8/K1Bk4 w - - 0 1"
SUFFICIENT_DIFFERENT = "8/8/8/8/8/2b5/8/K1kB4 w - - 0 1"
SPECIAL = [EN_PASSANT, PROMOTION, CHECKMATE, STALEMATE, INSUFFICIENT_SAME, SUFFICIENT_DIFFERENT]
PERFT_FENS = [fen for _, fen, _ in load_perft_table()]


@pytest.mark.parametrize("fen", PERFT_FENS + SPECIAL)
def test_round_trip(fen: str) -> None:
    assert to_fen(parse_fen(fen)) == fen


@pytest.mark.parametrize("fen", PERFT_FENS + SPECIAL)
def test_king_squares_and_oracle_agree(fen: str) -> None:
    s = parse_fen(fen)
    board = chess.Board(fen)
    assert s.king_squares == (board.king(chess.WHITE), board.king(chess.BLACK))
    assert s.board[s.king_squares[0]] == "K" and s.board[s.king_squares[1]] == "k"


def test_four_field_fen_defaults_the_clocks() -> None:
    s = parse_fen("8/8/8/8/8/2b5/8/K1kB4 w - -")
    assert (s.halfmove_clock, s.fullmove_number) == (0, 1)
    assert to_fen(s) == SUFFICIENT_DIFFERENT


def test_ep_square_is_kept_after_a_double_push() -> None:
    s = parse_fen(EN_PASSANT)
    assert s.ep_square == 45  # f6
    assert to_fen(s).split()[3] == "f6"


@pytest.mark.parametrize(
    "fen",
    [
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP w KQkq - 0 1",  # 7 ranks
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR1 w KQkq - 0 1",  # 9 squares in a rank
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKKNR w KQkq - 0 1",  # two white kings
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR x KQkq - 0 1",  # side x
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq e5 0 1",  # ep e5
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq f3 0 1",  # ep rank 3 with White to move
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq f6 0 1",  # ep rank 6 with Black to move
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - -1 1",  # negative halfmove
        "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 0",  # fullmove below 1
        "",
    ],
)
def test_bad_fens_raise_value_error(fen: str) -> None:
    with pytest.raises(ValueError):
        parse_fen(fen)


def test_start_fen_constant_round_trips() -> None:
    assert to_fen(parse_fen(START_FEN)) == START_FEN
