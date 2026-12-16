# Written by: Mostafa. Speed gate: every level answers within its time cap (times SPEED_SLACK).
from __future__ import annotations

import os
import time

import pytest

from minimax_chess.ai.levels import EASY, HARD, MEDIUM, Level
from minimax_chess.ai.search import alphabeta_search
from minimax_chess.ai.tt import TranspositionTable
from minimax_chess.core.game import ChessGame
from tests.conftest import load_perft_table

pytestmark = pytest.mark.speed

SLACK = float(os.environ.get("SPEED_SLACK", "1.0"))  # 1.0 locally, 1.5 in CI
FEN_NAMES = ("start", "kiwipete", "position4", "position5", "position6")
FENS = {name: fen for name, fen, _ in load_perft_table() if name in FEN_NAMES}


@pytest.mark.parametrize("name", FEN_NAMES)
@pytest.mark.parametrize("level", [EASY, MEDIUM, HARD], ids=lambda lv: lv.name)
def test_level_answers_within_cap(level: Level, name: str) -> None:
    """The level returns a legal move within time_cap * SPEED_SLACK + 0.1 s."""
    game = ChessGame(FENS[name])
    state = game.initial_state()
    tt = TranspositionTable() if level.use_tt else None  # a fresh table for Hard
    t0 = time.perf_counter()
    result = alphabeta_search(game, state, level, tt=tt)
    elapsed = time.perf_counter() - t0
    print(f"{level.name} on {name}: {elapsed:.2f}s, depth {result.depth}")
    assert result.move in game.actions(state)
    assert elapsed <= level.time_cap * SLACK + 0.1, f"{elapsed:.2f}s over cap {level.time_cap} x {SLACK}"
