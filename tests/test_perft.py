# Written by: Hisham. Perft tests: node counts of ChessGame against the Perft page, with a divide diff on failure.
from __future__ import annotations

import os

import pytest
from conftest import describe_divide_diff, divide, implemented, load_perft_table, oracle_divide, perft

from minimax_chess.core.fen import parse_fen
from minimax_chess.core.game import ChessGame

pytestmark = [
    pytest.mark.perft,
    pytest.mark.skipif(not implemented(lambda: ChessGame().actions(ChessGame().initial_state())),
                       reason="waiting on rules and ChessGame (task #5)"),
]

TABLE = load_perft_table()
CASES = [(name, fen, depth, counts[depth - 1]) for name, fen, counts in TABLE for depth in (1, 2, 3)]


def check(fen: str, depth: int, expected: int) -> None:
    """Assert the perft count of fen; on a mismatch, show where divide and python-chess differ."""
    game = ChessGame(fen)
    got = perft(game, game.initial_state(), depth)
    if got != expected:
        diff = describe_divide_diff(divide(game, game.initial_state(), depth), oracle_divide(fen, depth))
        pytest.fail(f"perft({depth}) of {fen}: got {got}, expected {expected}\nmoves whose counts differ:\n{diff}")


@pytest.mark.parametrize("name,fen,depth,expected", CASES, ids=[f"{n}-d{d}" for n, _, d, _ in CASES])
def test_perft_counts(name: str, fen: str, depth: int, expected: int) -> None:
    check(fen, depth, expected)


DEEP = [
    ("start", 4, 197_281),
    ("position3", 4, 43_238),
    ("position3", 5, 674_624),
]


@pytest.mark.skipif(os.environ.get("PERFT_DEEP") != "1", reason="set PERFT_DEEP=1 for the deep local checks")
@pytest.mark.parametrize("name,depth,expected", DEEP, ids=[f"{n}-d{d}" for n, d, _ in DEEP])
def test_perft_deep(name: str, depth: int, expected: int) -> None:
    fen = next(f for n, f, _ in TABLE if n == name)
    check(fen, depth, expected)


def test_perft_table_depth_one_matches_legal_move_count() -> None:
    for _, fen, counts in TABLE:
        game = ChessGame(fen)
        assert len(game.actions(parse_fen(fen))) == counts[0]
