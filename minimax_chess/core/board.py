# Written by: Mounir. Square helpers, piece lookup, precomputed attack tables, board text.
from __future__ import annotations

from minimax_chess.core.types import BLACK, BLACK_PIECES, EMPTY, FILES, WHITE, WHITE_PIECES, Color


def square(file: int, rank: int) -> int:
    """Return the square index for file 0..7 and rank 0..7 (a1 = 0)."""
    return rank * 8 + file


def file_of(sq: int) -> int:
    """Return the file 0..7 of a square."""
    return sq & 7


def rank_of(sq: int) -> int:
    """Return the rank 0..7 of a square."""
    return sq >> 3


def square_name(sq: int) -> str:
    """Return the algebraic name of a square, for example 0 -> 'a1', 28 -> 'e4'."""
    return FILES[sq & 7] + str((sq >> 3) + 1)


def parse_square(name: str) -> int:
    """Return the index of an algebraic square name. Raise ValueError if it is not a1..h8."""
    if len(name) != 2 or name[0] not in FILES or name[1] not in "12345678":
        raise ValueError(f"bad square name: {name!r}")
    return square(FILES.index(name[0]), int(name[1]) - 1)


def color_of(piece: str) -> Color | None:
    """Return WHITE for an uppercase letter, BLACK for lowercase, None for EMPTY."""
    if piece in WHITE_PIECES:
        return WHITE
    if piece in BLACK_PIECES:
        return BLACK
    return None


def piece_type(piece: str) -> str:
    """Return the lowercase piece letter ('p', 'n', 'b', 'r', 'q', 'k'), or EMPTY."""
    return piece.lower()


def board_to_text(board: tuple[str, ...]) -> str:
    """Return the board as 8 lines of letters and dots, rank 8 first, files a to h."""
    return "\n".join("".join(board[rank * 8 : rank * 8 + 8]) for rank in range(7, -1, -1))


_KNIGHT = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
_KING = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
_ROOK_DIRS = ((0, 1), (0, -1), (1, 0), (-1, 0))  # N, S, E, W
_BISHOP_DIRS = ((1, 1), (-1, 1), (1, -1), (-1, -1))  # NE, NW, SE, SW


def _jumps(deltas: tuple[tuple[int, int], ...]) -> tuple[tuple[int, ...], ...]:
    """Return, for every square, the squares reached by one (file, rank) delta without leaving the board."""
    table = []
    for sq in range(64):
        f, r = sq & 7, sq >> 3
        table.append(tuple(square(f + df, r + dr) for df, dr in deltas
                           if 0 <= f + df < 8 and 0 <= r + dr < 8))
    return tuple(table)


def _rays(dirs: tuple[tuple[int, int], ...]) -> tuple[tuple[tuple[int, ...], ...], ...]:
    """Return, for every square and direction, the squares walked outward until the board edge."""
    table = []
    for sq in range(64):
        f, r = sq & 7, sq >> 3
        rays = []
        for df, dr in dirs:
            ray = []
            nf, nr = f + df, r + dr
            while 0 <= nf < 8 and 0 <= nr < 8:
                ray.append(square(nf, nr))
                nf += df
                nr += dr
            rays.append(tuple(ray))
        table.append(tuple(rays))
    return tuple(table)


def _pawn_attacks(step: int) -> tuple[tuple[int, ...], ...]:
    """Return, for every square, the diagonal squares one rank forward (step = +1 or -1)."""
    table = []
    for sq in range(64):
        f, r = sq & 7, sq >> 3
        table.append(tuple(square(f + df, r + step) for df in (-1, 1)
                           if 0 <= f + df < 8 and 0 <= r + step < 8))
    return tuple(table)


KNIGHT_TARGETS: tuple[tuple[int, ...], ...] = _jumps(_KNIGHT)  # 64 entries
KING_TARGETS: tuple[tuple[int, ...], ...] = _jumps(_KING)  # 64 entries
ROOK_RAYS: tuple[tuple[tuple[int, ...], ...], ...] = _rays(_ROOK_DIRS)  # [sq][dir] -> squares outward
BISHOP_RAYS: tuple[tuple[tuple[int, ...], ...], ...] = _rays(_BISHOP_DIRS)  # [sq][dir] -> squares outward
PAWN_ATTACKS: tuple[tuple[tuple[int, ...], ...], ...] = (_pawn_attacks(1), _pawn_attacks(-1))  # [Color][sq]

assert EMPTY not in WHITE_PIECES + BLACK_PIECES  # color_of relies on EMPTY matching neither string
