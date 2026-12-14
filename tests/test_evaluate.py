# Written by: Mostafa. Unit tests for the static evaluation and game phase.
from __future__ import annotations

from time import perf_counter

import pytest

from minimax_chess.ai.evaluate import evaluate, game_phase
from minimax_chess.core.fen import parse_fen
from minimax_chess.core.types import BLACK, START_FEN, WHITE

# The six Perft page FENs.
PERFT_FENS = [
    START_FEN,
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",
    "r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",
    "rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",
    "r4rk1/1pp1qppp/p1np1n2/2b1p1B1/2B1P1b1/P1NP1N2/1PP1QPPP/R4RK1 w - - 0 10",
]
KIWIPETE = PERFT_FENS[1]


def mirror_fen(fen: str) -> str:
    """Return the FEN with colours swapped, ranks flipped and the side to move swapped."""
    placement, side, castling, ep, *clocks = fen.split()
    flipped = "/".join(reversed(placement.split("/"))).swapcase()
    side = "b" if side == "w" else "w"
    if castling != "-":
        castling = "".join(sorted(castling.swapcase(), key="KQkq".index))
    return " ".join([flipped, side, castling, ep, *clocks])


def test_start_position_is_zero_for_both_colours() -> None:
    s = parse_fen(START_FEN)
    assert evaluate(s, WHITE) == 0
    assert evaluate(s, BLACK) == 0


@pytest.mark.parametrize("fen", PERFT_FENS)
def test_scores_are_opposite_for_the_two_colours(fen: str) -> None:
    s = parse_fen(fen)
    assert evaluate(s, WHITE) == -evaluate(s, BLACK)


@pytest.mark.parametrize("fen", PERFT_FENS)
def test_mirrored_position_negates_the_score(fen: str) -> None:
    s, m = parse_fen(fen), parse_fen(mirror_fen(fen))
    assert evaluate(m, WHITE) == -evaluate(s, WHITE)
    assert evaluate(m, BLACK) == -evaluate(s, BLACK)


def test_extra_white_queen_is_clearly_good_for_white() -> None:
    s = parse_fen("rnb1kbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1")
    assert evaluate(s, WHITE) > 800
    assert evaluate(s, BLACK) < -800


def test_advanced_white_pawn_scores_higher_than_a_home_pawn() -> None:
    home = parse_fen("4k3/8/8/8/8/8/P7/4K3 w - - 0 1")
    advanced = parse_fen("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    assert evaluate(advanced, WHITE) > evaluate(home, WHITE)


def test_game_phase_bounds() -> None:
    assert game_phase(parse_fen(START_FEN)) == 24
    assert game_phase(parse_fen("4k3/pppppppp/8/8/8/8/PPPPPPPP/4K3 w - - 0 1")) == 0
    assert game_phase(parse_fen("4k3/8/8/8/8/QQQQQQQQ/QQQQQQQQ/4K3 w - - 0 1")) == 24  # capped


def test_ten_thousand_evaluations_are_fast() -> None:
    s = parse_fen(KIWIPETE)
    start = perf_counter()
    for _ in range(10_000):
        evaluate(s, WHITE)
    assert perf_counter() - start < 0.5
