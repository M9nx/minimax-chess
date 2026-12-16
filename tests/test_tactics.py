# Written by: Mostafa. Tactics gate: the first 30 Win At Chess positions solved on Hard (needs tests/data/wac.epd).
from __future__ import annotations

import chess
import pytest

from minimax_chess.ai.levels import HARD
from minimax_chess.ai.search import alphabeta_search
from minimax_chess.ai.tt import TranspositionTable
from minimax_chess.core.game import ChessGame
from tests.conftest import DATA

pytestmark = pytest.mark.tactics

WAC_FILE = DATA / "wac.epd"
POSITIONS = 30      # WAC.001 to WAC.030
MIN_SOLVED = 15     # the team floor (measured 18 of 30); raise it after a new measurement, never lower it

if not WAC_FILE.exists():
    pytest.skip("tests/data/wac.epd is missing; run scripts/fetch_test_data.py", allow_module_level=True)


def load_wac(count: int) -> list[tuple[str, str, list[str]]]:
    """Return (id, FEN, best moves as UCI text) for the first count WAC lines that have a bm opcode."""
    rows: list[tuple[str, str, list[str]]] = []
    for line in WAC_FILE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        board, ops = chess.Board.from_epd(line)
        if "bm" not in ops:  # an am (avoid move) line has no best move to match
            print(f"skipped {ops.get('id')}: no bm opcode")
            continue
        rows.append((str(ops["id"]), board.fen(en_passant="fen"), [m.uci() for m in ops["bm"]]))
        if len(rows) == count:
            break
    return rows


def test_wac_first_30_on_hard() -> None:
    """Hard (2 s per move, fresh TT each position) finds a best move in at least MIN_SOLVED of 30 WAC positions."""
    solved: list[str] = []
    for pos_id, fen, best in load_wac(POSITIONS):
        game = ChessGame(fen)
        result = alphabeta_search(game, game.initial_state(), HARD, tt=TranspositionTable())
        played = game.move_to_uci(result.move) if result.move is not None else "none"
        hit = played in best
        print(f"{pos_id}: played {played}, best {'/'.join(best)}, depth {result.depth}, "
              f"{result.elapsed:.2f}s -> {'solved' if hit else 'missed'}")
        if hit:
            solved.append(pos_id)
    print(f"solved {len(solved)} of {POSITIONS}: {', '.join(solved)}")
    assert len(solved) >= MIN_SOLVED, f"solved {len(solved)} of {POSITIONS}, floor is {MIN_SOLVED}"
