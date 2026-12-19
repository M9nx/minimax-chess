# Written by: Mounir. Zobrist keys and the full position hash. Imports only types.py (movegen imports this module).
from __future__ import annotations

import random
from typing import Final

from minimax_chess.core.types import BLACK, BLACK_PIECES, EMPTY, WHITE_PIECES, Color


def _build() -> tuple[dict[str, tuple[int, ...]], tuple[int, ...], tuple[int, ...], int]:
    """Return (piece keys, castling keys, ep file keys, side key) drawn from one fixed-seed generator.

    The fixed seed makes every hash identical on every run, so bugs are reproducible.
    """
    rng = random.Random(20261212)
    pieces: dict[str, tuple[int, ...]] = {EMPTY: (0,) * 64}
    for letter in WHITE_PIECES + BLACK_PIECES:
        pieces[letter] = tuple(rng.getrandbits(64) for _ in range(64))
    castling = (0,) + tuple(rng.getrandbits(64) for _ in range(15))  # mask 0 (no rights) hashes to 0
    ep_files = tuple(rng.getrandbits(64) for _ in range(8))
    side = rng.getrandbits(64)
    return pieces, castling, ep_files, side


_PIECE_KEYS, _CASTLING_KEYS, _EP_KEYS, _SIDE = _build()
SIDE_KEY: Final[int] = _SIDE  # XOR in when Black is to move


def piece_key(piece: str, sq: int) -> int:
    """Return the 64-bit key for piece letter on square sq (0 for EMPTY)."""
    return _PIECE_KEYS[piece][sq]


def castling_key(castling: int) -> int:
    """Return the key for a castling mask 0..15."""
    return _CASTLING_KEYS[castling]


def ep_key(ep_square: int | None) -> int:
    """Return 0 when ep_square is None, else the key for its file. The caller XORs it only when a legal ep capture exists."""
    if ep_square is None:
        return 0
    return _EP_KEYS[ep_square & 7]


def hash_position(board: tuple[str, ...], turn: Color, castling: int, ep_square: int | None) -> int:
    """Return the XOR of every piece key, the castling key, ep_key(ep_square), and SIDE_KEY if Black is to move.

    ep_square is hashed as given. Callers pass effective_ep(board, turn, ep_square), which is None
    unless the side to move has a legal en passant capture. The FEN keeps the raw ep_square either way.
    """
    h = _CASTLING_KEYS[castling] ^ ep_key(ep_square)
    if turn is BLACK:
        h ^= SIDE_KEY
    keys = _PIECE_KEYS
    for sq, piece in enumerate(board):
        h ^= keys[piece][sq]
    return h
