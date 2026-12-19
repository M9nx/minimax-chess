# minimax_chess/core/types.py
# Written by: Mostafa. Shared value types and constants for every layer.
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from typing import Final

class Color(IntEnum):
    WHITE = 0
    BLACK = 1

    def other(self) -> Color:
        """Return the opposite colour."""
        return Color.BLACK if self is Color.WHITE else Color.WHITE

WHITE: Final = Color.WHITE
BLACK: Final = Color.BLACK

EMPTY: Final[str] = "."
WHITE_PIECES: Final[str] = "PNBRQK"
BLACK_PIECES: Final[str] = "pnbrqk"
PROMOTION_PIECES: Final[tuple[str, ...]] = ("q", "r", "b", "n")  # lowercase, this order

# Squares: index = rank * 8 + file, so a1 = 0, h1 = 7, a8 = 56, h8 = 63.
FILES: Final[str] = "abcdefgh"
A1, B1, C1, D1, E1, F1, G1, H1 = range(0, 8)
A8, B8, C8, D8, E8, F8, G8, H8 = range(56, 64)

# Castling rights bit mask.
WK: Final[int] = 1  # White king side  (K)
WQ: Final[int] = 2  # White queen side (Q)
BK: Final[int] = 4  # Black king side  (k)
BQ: Final[int] = 8  # Black queen side (q)

START_FEN: Final[str] = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

class MoveFlag(IntEnum):
    QUIET = 0
    DOUBLE_PUSH = 1
    CAPTURE = 2
    EN_PASSANT = 3
    CASTLE_KING = 4
    CASTLE_QUEEN = 5
    PROMOTION = 6
    PROMOTION_CAPTURE = 7

@dataclass(frozen=True, slots=True)
class Move:
    """One move. promotion is a lowercase letter from PROMOTION_PIECES or None."""
    from_sq: int
    to_sq: int
    promotion: str | None = None
    flag: MoveFlag = MoveFlag.QUIET

@dataclass(frozen=True, slots=True)
class State:
    """An immutable position. Only ChessGame and core/ create new States."""
    board: tuple[str, ...]          # 64 entries, a1 = 0 ... h8 = 63, letters or EMPTY
    turn: Color                     # side to move
    castling: int                   # WK | WQ | BK | BQ bits still available
    ep_square: int | None           # square behind a pawn that just moved two, else None
    halfmove_clock: int             # plies since the last capture or pawn move
    fullmove_number: int            # starts at 1, +1 after each Black move
    king_squares: tuple[int, int]   # (white king square, black king square)
    zobrist: int                    # 64-bit hash of board, turn, castling, ep_square
    history: tuple[int, ...]        # hashes of earlier positions since the last capture or pawn move

@dataclass(frozen=True, slots=True)
class Outcome:
    """How a finished game ended. winner is None for a draw."""
    winner: Color | None
    reason: str  # "checkmate", "stalemate", "fifty-move", "threefold", "insufficient-material" or "resign"

class IllegalMoveError(ValueError):
    """Raised by ChessGame for a move that is not legal. reason is a sentence for the user."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason
