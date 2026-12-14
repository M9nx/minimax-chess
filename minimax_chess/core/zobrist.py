# Written by: Yahia. Zobrist hashing keys and position hash (stub returns 0 until task #3 lands).
from __future__ import annotations

from typing import Final

from minimax_chess.core.types import Color

SIDE_KEY: Final[int] = 0  # XOR in when Black is to move; real key lands with task #3


def piece_key(piece: str, sq: int) -> int:
    """Return the key for a piece letter on a square (stub: 0)."""
    return 0


def castling_key(castling: int) -> int:
    """Return the key for a 0..15 castling mask (stub: 0)."""
    return 0


def ep_key(ep_square: int | None) -> int:
    """Return 0 when ep_square is None, else a key per file (stub: 0)."""
    return 0


def hash_position(board: tuple[str, ...], turn: Color, castling: int, ep_square: int | None) -> int:
    """Return the 64-bit hash of a position (stub: 0)."""
    return 0
