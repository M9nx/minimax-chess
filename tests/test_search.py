# Written by: Mounir. Tests for Searcher and alphabeta_search: toy games, time cap, Easy randomness, ordering and mates.
from __future__ import annotations

import os
import random

import chess
import pytest
from toy_game import TreeGame, WideGame

from minimax_chess.ai.levels import EASY, HARD, MEDIUM, Level
from minimax_chess.ai.search import INF, MATE, Searcher, alphabeta_search
from minimax_chess.ai.tt import TranspositionTable
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import START_FEN

SPEED_SLACK = float(os.environ.get("SPEED_SLACK", "1.0"))
KIWIPETE = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"

# Mate in one (the last one has Black to move). Each is confirmed with python-chess inside the test.
MATE_IN_1 = [
    "6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1",
    "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1",
    "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
    "r3k3/8/8/8/8/8/5PPP/6K1 b - - 0 1",
]
# King and rook against king, mate in two. Confirmed with python-chess by brute force inside the test.
MATE_IN_2 = [
    "8/8/5K2/7k/8/8/8/4R3 w - - 0 1",
    "3K4/k7/4R3/8/8/8/8/8 w - - 0 1",
]


def toy_level(depth: int = 2, cap: float = 5.0, margin: int = 0) -> Level:
    """Return a level for the toy games (no ordering and no TT: they have no board)."""
    return Level("Toy", depth, cap, False, False, margin)


def mates_in_one(board: chess.Board) -> bool:
    """Return True if the side to move in board has a move that gives checkmate."""
    for move in list(board.legal_moves):
        board.push(move)
        mated = board.is_checkmate()
        board.pop()
        if mated:
            return True
    return False


def forces_mate_in_two(board: chess.Board, move: chess.Move) -> bool:
    """Return True if after move every reply allows a mate in one (a forced mate in two)."""
    board.push(move)
    try:
        if board.is_game_over():
            return board.is_checkmate()
        for reply in list(board.legal_moves):
            board.push(reply)
            ok = mates_in_one(board)
            board.pop()
            if not ok:
                return False
        return True
    finally:
        board.pop()


# ---- toy games ------------------------------------------------------------


def test_tree_game_value_and_move() -> None:
    game = TreeGame()
    result = Searcher(game, toy_level(), eval_fn=game.eval_fn).search(game.initial_state())
    assert result.score == 3
    assert result.move is not None and result.move.to_sq == 1  # a1
    assert result.depth == 2


def test_tree_game_alpha_beta_evaluates_seven_leaves() -> None:
    game = TreeGame()
    leaves: list[int] = []

    def counting_eval(state, player):  # type: ignore[no-untyped-def]
        leaves.append(1)
        return game.eval_fn(state, player)

    searcher = Searcher(game, toy_level(), eval_fn=counting_eval)
    root = game.initial_state()
    searcher.ai_player = game.player(root)
    searcher.root_depth = 2
    assert searcher.max_value(root, -INF, INF, 2) == 3
    assert len(leaves) == 7  # not 9


def test_time_cap_on_the_wide_game() -> None:
    game = WideGame()
    searcher = Searcher(game, toy_level(depth=50, cap=0.3), eval_fn=game.eval_fn)
    result = searcher.search(game.initial_state())
    assert result.move is not None and result.depth >= 1
    assert result.elapsed <= 0.3 * SPEED_SLACK + 0.1


def test_fake_clock_stops_the_search_at_the_first_deadline_check() -> None:
    ticks = iter(range(10_000))
    game = WideGame()
    searcher = Searcher(game, toy_level(depth=50, cap=1.0), eval_fn=game.eval_fn, clock=lambda: next(ticks) * 3.0)
    result = searcher.search(game.initial_state())
    assert result.nodes == 512  # the deadline is only checked when the node count reaches a multiple of 512
    assert result.move is not None and 1 <= result.depth < 50  # the unfinished depth was dropped


# ---- chess: general behaviour ----------------------------------------------


def test_returns_a_legal_move_and_does_not_change_the_state() -> None:
    game = ChessGame(KIWIPETE)
    state = game.initial_state()
    saved = (state.board, state.castling, state.zobrist, state.history)
    for level, tt in ((EASY, None), (MEDIUM, None), (HARD, TranspositionTable())):
        result = alphabeta_search(game, state, level, tt, random.Random(1))
        assert result.move in game.actions(state)
        assert result.depth >= 1 and result.nodes > 0 and result.elapsed >= 0
    assert (state.board, state.castling, state.zobrist, state.history) == saved


def test_no_legal_move_returns_none() -> None:
    game = ChessGame("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3")  # checkmate
    result = alphabeta_search(game, game.initial_state(), MEDIUM)
    assert result.move is None and result.depth == 0


def test_a_single_legal_move_is_returned_at_depth_one() -> None:
    game = ChessGame("8/1p6/8/8/Kq6/4k3/8/8 w - - 0 1")  # the king is in check and has exactly one move (a4b4)
    state = game.initial_state()
    assert len(game.actions(state)) == 1
    result = alphabeta_search(game, state, HARD, TranspositionTable())
    assert game.move_to_uci(result.move) == "a4b4" and result.depth == 1


def test_timeout_still_returns_a_move_from_a_finished_depth() -> None:
    game = ChessGame(KIWIPETE)
    state = game.initial_state()
    level = Level("Tight", 10, 0.0, True, False, 0)
    result = alphabeta_search(game, state, level)
    assert result.move in game.actions(state)
    assert 1 <= result.depth < level.max_depth  # the unfinished depth was dropped


def test_ordering_reduces_nodes_at_the_same_depth() -> None:
    game = ChessGame(START_FEN)
    state = game.initial_state()
    off = alphabeta_search(game, state, Level("Off", 3, 60.0, False, False, 0))
    on = alphabeta_search(game, state, Level("On", 3, 60.0, True, False, 0))
    assert off.depth == on.depth == 3
    assert on.nodes < off.nodes
    assert on.score == off.score  # ordering never changes the value


def test_hard_with_a_shared_tt_returns_legal_moves_across_searches() -> None:
    game = ChessGame(START_FEN)
    tt = TranspositionTable()
    state = game.initial_state()
    for _ in range(2):
        result = alphabeta_search(game, state, Level("H3", 3, 60.0, True, True, 0), tt)
        assert result.move in game.actions(state)
        state = game.result(state, result.move)
    assert len(tt) > 0


def test_easy_only_picks_moves_within_the_margin() -> None:
    game = ChessGame(START_FEN)
    state = game.initial_state()
    level = Level("EasyTest", 2, 60.0, False, False, EASY.random_margin)  # same margin, no time pressure
    probe = Searcher(game, Level("Probe", 2, 60.0, False, False, 0))
    probe.ai_player = game.player(state)
    probe.root_depth = 2
    chosen = set()
    for seed in range(12):
        result = alphabeta_search(game, state, level, None, random.Random(seed))
        assert result.depth == 2
        value = probe.min_value(game.result(state, result.move), -INF, INF, 1)
        assert value >= result.score - level.random_margin
        chosen.add(result.move)
    assert len(chosen) > 1  # the randomness is real: not always the same move


# ---- chess: mates ----------------------------------------------------------


@pytest.mark.parametrize("fen", MATE_IN_1)
@pytest.mark.parametrize("level", [EASY, MEDIUM, HARD], ids=lambda lv: lv.name)
def test_mate_in_one_is_found_at_every_level(fen: str, level: Level) -> None:
    oracle = chess.Board(fen)
    assert mates_in_one(oracle)
    game = ChessGame(fen)
    state = game.initial_state()
    tt = TranspositionTable() if level.use_tt else None
    result = alphabeta_search(game, state, level, tt, random.Random(3))
    assert result.move is not None and result.score >= MATE - 10
    oracle.push_uci(game.move_to_uci(result.move))
    assert oracle.is_checkmate()


@pytest.mark.parametrize("fen", MATE_IN_2)
@pytest.mark.parametrize("level", [MEDIUM, HARD], ids=lambda lv: lv.name)
def test_mate_in_two_is_found_at_medium_and_hard(fen: str, level: Level) -> None:
    oracle = chess.Board(fen)
    assert not mates_in_one(oracle)
    assert any(forces_mate_in_two(oracle, m) for m in list(oracle.legal_moves))
    game = ChessGame(fen)
    state = game.initial_state()
    tt = TranspositionTable() if level.use_tt else None
    result = alphabeta_search(game, state, level, tt, random.Random(3))
    assert result.move is not None and result.score >= MATE - 10
    assert forces_mate_in_two(oracle, chess.Move.from_uci(game.move_to_uci(result.move)))
