# Written by: Yahia. Tests for the Zobrist keys and the position hash.
from __future__ import annotations

import random

from minimax_chess.core.fen import parse_fen
from minimax_chess.core.game import ChessGame
from minimax_chess.core.movegen import effective_ep
from minimax_chess.core.types import BLACK, EMPTY, START_FEN, WHITE, State
from minimax_chess.core.zobrist import SIDE_KEY, castling_key, ep_key, hash_position, piece_key


def full_hash(s: State) -> int:
    """Return the hash recomputed from scratch for state s."""
    return hash_position(s.board, s.turn, s.castling, effective_ep(s.board, s.turn, s.ep_square))


def test_start_position_hash_is_real_and_stable() -> None:
    s = parse_fen(START_FEN)
    assert s.zobrist != 0
    assert s.zobrist == hash_position(s.board, s.turn, s.castling, None)
    assert parse_fen(START_FEN).zobrist == s.zobrist
    assert hash_position(s.board, s.turn, s.castling, None) == s.zobrist  # repeated calls agree


def test_special_keys() -> None:
    assert piece_key(EMPTY, 0) == 0 and piece_key(EMPTY, 63) == 0
    assert ep_key(None) == 0
    assert castling_key(0) == 0
    assert piece_key("P", 8) != piece_key("p", 8) != 0
    assert SIDE_KEY != 0


def test_side_to_move_changes_the_hash() -> None:
    s = parse_fen(START_FEN)
    assert hash_position(s.board, BLACK, s.castling, None) == hash_position(s.board, WHITE, s.castling, None) ^ SIDE_KEY


def test_ep_argument_changes_the_hash() -> None:
    s = parse_fen(START_FEN)
    assert hash_position(s.board, WHITE, s.castling, 40) != hash_position(s.board, WHITE, s.castling, None)
    assert ep_key(40) == ep_key(32 + 8)  # same file, same key
    assert ep_key(40) != ep_key(41)


def test_ep_square_is_hashed_only_when_the_caller_passes_it() -> None:
    # After e4 the FEN keeps e3, but no black pawn can capture it, so the stored hash has no ep part.
    g = ChessGame()
    after_e4 = g.result(g.initial_state(), g.uci_to_move(g.initial_state(), "e2e4"))
    assert after_e4.ep_square is not None
    assert after_e4.zobrist == hash_position(after_e4.board, after_e4.turn, after_e4.castling, None)


def test_incremental_hash_matches_full_hash_in_random_games() -> None:
    rng = random.Random(2026)
    for _ in range(8):
        g = ChessGame()
        s = g.initial_state()
        for _ in range(120):
            assert s.zobrist == full_hash(s)
            moves = g.actions(s)
            if not moves or g.terminal_test(s):
                break
            s = g.result(s, rng.choice(moves))


def test_transpositions_hash_equal() -> None:
    g = ChessGame()

    def play(text: str) -> State:
        s = g.initial_state()
        for t in text.split():
            s = g.result(s, g.uci_to_move(s, t))
        return s

    assert play("g1f3 g8f6 b1c3 b8c6").zobrist == play("b1c3 b8c6 g1f3 g8f6").zobrist
