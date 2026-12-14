# Written by: Mounir. Square helpers, piece helpers and precomputed move tables.
from __future__ import annotations

from minimax_chess.core.types import Color


def square(file: int, rank: int) -> int:
    """Return the square index for a file and rank (0..7 each)."""
    raise NotImplementedError("task #2")


def file_of(sq: int) -> int:
    """Return the file (0..7) of a square index."""
    raise NotImplementedError("task #2")


def rank_of(sq: int) -> int:
    """Return the rank (0..7) of a square index."""
    raise NotImplementedError("task #2")


def square_name(sq: int) -> str:
    """Return the algebraic name of a square, 0 -> "a1", 63 -> "h8"."""
    raise NotImplementedError("task #2")


def parse_square(name: str) -> int:
    """Return the square index for a name like "e4" -> 28; raise ValueError on bad input."""
    raise NotImplementedError("task #2")


def color_of(piece: str) -> Color | None:
    """Return the colour of a piece letter, or None for EMPTY."""
    raise NotImplementedError("task #2")


def piece_type(piece: str) -> str:
    """Return the lowercase piece letter; EMPTY stays EMPTY."""
    raise NotImplementedError("task #2")


def board_to_text(board: tuple[str, ...]) -> str:
    """Return 8 lines of text, rank 8 first, letters and "."."""
    raise NotImplementedError("task #2")


KNIGHT_TARGETS: tuple[tuple[int, ...], ...] = ()  # [sq] -> knight destination squares; filled by task #2
KING_TARGETS: tuple[tuple[int, ...], ...] = ()  # [sq] -> king destination squares; filled by task #2
ROOK_RAYS: tuple[tuple[tuple[int, ...], ...], ...] = ()  # [sq] -> 4 rays, each ordered outward; filled by task #2
BISHOP_RAYS: tuple[tuple[tuple[int, ...], ...], ...] = ()  # [sq] -> 4 diagonal rays, outward; filled by task #2
PAWN_ATTACKS: tuple[tuple[tuple[int, ...], ...], ...] = ()  # [color][sq] -> squares attacked; filled by task #2
