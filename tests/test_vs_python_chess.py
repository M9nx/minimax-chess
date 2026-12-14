# Written by: Hisham. Plays 200 seeded random games and compares ChessGame with python-chess after every ply.
from __future__ import annotations

import random

import chess
import pytest
from conftest import ZOBRIST_SKIP_REASON, implemented, zobrist_is_real

from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import BLACK, WHITE

pytestmark = [
    pytest.mark.compare,
    pytest.mark.skipif(not implemented(lambda: ChessGame().actions(ChessGame().initial_state())),
                       reason="waiting on rules and ChessGame (task #5)"),
    pytest.mark.skipif(not zobrist_is_real(), reason=ZOBRIST_SKIP_REASON),
]

BATCHES = 10
GAMES_PER_BATCH = 20
MAX_PLIES = 200


def oracle_terminal(board: chess.Board) -> bool:
    """Return True when python-chess says the game is over by the same rules as ChessGame.

    Checkmate, stalemate, insufficient material, the fifty-move rule at halfmove 100 and a threefold
    repetition of the current position. is_game_over(claim_draw=True) is not used because it also looks
    one move ahead for repetitions and the fifty-move rule.
    """
    return (board.is_checkmate() or board.is_stalemate() or board.is_insufficient_material()
            or board.is_fifty_moves() or board.is_repetition(3))


def reason_holds(board: chess.Board, reason: str) -> bool:
    """Return True if python-chess agrees with the end-of-game reason named by ChessGame."""
    return {
        "checkmate": board.is_checkmate,
        "stalemate": board.is_stalemate,
        "insufficient-material": board.is_insufficient_material,
        "fifty-move": board.is_fifty_moves,
        "threefold": lambda: board.is_repetition(3),
    }[reason]()


@pytest.mark.parametrize("batch", range(BATCHES))
def test_random_games_match_python_chess(batch: int) -> None:
    for game_no in range(GAMES_PER_BATCH):
        seed = batch * 1000 + game_no
        rng = random.Random(seed)
        game, board = ChessGame(), chess.Board()
        state = game.initial_state()
        moves_played: list[str] = []
        for ply in range(MAX_PLIES):
            where = f"seed {seed}, ply {ply}, moves {' '.join(moves_played)}"
            ours = sorted(game.move_to_uci(a) for a in game.actions(state))
            theirs = sorted(m.uci() for m in board.legal_moves)
            assert ours == theirs, f"legal moves differ ({where}): {set(ours) ^ set(theirs)}"
            assert game.to_fen(state) == board.fen(en_passant="fen"), f"FEN differs ({where})"
            assert game.in_check(state) == board.is_check(), f"check differs ({where})"
            assert all(game.uci_to_move(state, t) in game.actions(state) for t in ours), f"uci round trip ({where})"
            assert game.terminal_test(state) == oracle_terminal(board), f"game over differs ({where})"
            if game.terminal_test(state):
                result = game.outcome(state)
                assert result is not None and reason_holds(board, result.reason), f"reason differs ({where})"
                if result.reason == "checkmate":
                    assert result.winner == (WHITE if board.turn == chess.BLACK else BLACK)
                break
            text = rng.choice(theirs)
            state = game.result(state, game.uci_to_move(state, text))
            board.push_uci(text)
            moves_played.append(text)
