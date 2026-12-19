# Written by: Mostafa. Reads and writes FEN strings.
from __future__ import annotations

from minimax_chess.core.board import parse_square, rank_of, square_name
from minimax_chess.core.movegen import effective_ep
from minimax_chess.core.types import (
    A1,
    A8,
    BK,
    BLACK,
    BLACK_PIECES,
    BQ,
    E1,
    E8,
    EMPTY,
    H1,
    H8,
    WHITE,
    WHITE_PIECES,
    WK,
    WQ,
    Color,
    State,
)
from minimax_chess.core.zobrist import hash_position

_LETTERS = WHITE_PIECES + BLACK_PIECES
_PAWN, _ROOK, _KING = 0, 3, 5
# Castling letters in FEN order, with their bit, king square, rook square, king letter and rook letter.
_RIGHTS: tuple[tuple[str, int, int, int, str, str], ...] = (
    (WHITE_PIECES[_KING], WK, E1, H1, WHITE_PIECES[_KING], WHITE_PIECES[_ROOK]),
    (WHITE_PIECES[4], WQ, E1, A1, WHITE_PIECES[_KING], WHITE_PIECES[_ROOK]),
    (BLACK_PIECES[_KING], BK, E8, H8, BLACK_PIECES[_KING], BLACK_PIECES[_ROOK]),
    (BLACK_PIECES[4], BQ, E8, A8, BLACK_PIECES[_KING], BLACK_PIECES[_ROOK]),
)


def _parse_placement(placement: str) -> tuple[str, ...]:
    """Return the 64-square board for a FEN placement field; raise ValueError if it is malformed."""
    ranks = placement.split("/")
    if len(ranks) != 8:
        raise ValueError(f"placement needs 8 ranks, got {len(ranks)}")
    board = [EMPTY] * 64
    for i, text in enumerate(ranks):
        base = (7 - i) * 8
        file = 0
        for ch in text:
            if ch in "12345678":
                file += int(ch)
            elif ch in _LETTERS:
                if file < 8:
                    board[base + file] = ch
                file += 1
            else:
                raise ValueError(f"bad character {ch!r} in rank {8 - i}")
            if file > 8:
                raise ValueError(f"rank {8 - i} has more than 8 squares")
        if file != 8:
            raise ValueError(f"rank {8 - i} has {file} squares, expected 8")
    return tuple(board)


def parse_fen(fen: str) -> State:
    """Return the State described by a FEN string.

    Accepts the 6-field form and the 4-field form (clocks default to 0 and 1).
    Raise ValueError with a short reason if the FEN is malformed.
    """
    fields = fen.split()
    if len(fields) not in (4, 6):
        raise ValueError(f"FEN needs 4 or 6 fields, got {len(fields)}")
    placement, side, castling_text, ep_text = fields[:4]

    board = _parse_placement(placement)
    for color_pieces, name in ((WHITE_PIECES, "white"), (BLACK_PIECES, "black")):
        if board.count(color_pieces[_KING]) != 1:
            raise ValueError(f"need exactly one {name} king")
    for sq, piece in enumerate(board):
        if piece in (WHITE_PIECES[_PAWN], BLACK_PIECES[_PAWN]) and rank_of(sq) in (0, 7):
            raise ValueError("pawn on the first or last rank")

    if side == "w":
        turn = WHITE
    elif side == "b":
        turn = BLACK
    else:
        raise ValueError(f"side to move must be w or b, got {side!r}")

    castling = 0
    if castling_text != "-":
        order = [r[0] for r in _RIGHTS]
        positions = [order.index(c) if c in order else -1 for c in castling_text]
        if not positions or -1 in positions or positions != sorted(set(positions)):
            raise ValueError(f"bad castling field {castling_text!r}")
        for letter, bit, king_sq, rook_sq, king, rook in _RIGHTS:
            if letter in castling_text:
                if board[king_sq] != king or board[rook_sq] != rook:
                    raise ValueError(f"castling right {letter} without king and rook on their squares")
                castling |= bit

    ep_square: int | None = None
    if ep_text != "-":
        ep_square = parse_square(ep_text)
        wanted_rank = 5 if turn is WHITE else 2  # White to move: Black just pushed, ep on rank 6; Black to move: rank 3
        if rank_of(ep_square) != wanted_rank:
            raise ValueError(f"en passant square {ep_text} does not match the side to move")

    halfmove, fullmove = 0, 1
    if len(fields) == 6:
        if not (fields[4].isascii() and fields[4].isdigit()):
            raise ValueError(f"halfmove clock must be a non-negative integer, got {fields[4]!r}")
        if not (fields[5].isascii() and fields[5].isdigit()) or int(fields[5]) < 1:
            raise ValueError(f"fullmove number must be an integer >= 1, got {fields[5]!r}")
        halfmove, fullmove = int(fields[4]), int(fields[5])

    kings = (board.index(WHITE_PIECES[_KING]), board.index(BLACK_PIECES[_KING]))
    zob = hash_position(board, turn, castling, effective_ep(board, turn, ep_square))
    return State(board, turn, castling, ep_square, halfmove, fullmove, kings, zob, ())


def _side_letter(turn: Color) -> str:
    """Return 'w' or 'b' for a colour."""
    return "w" if turn is WHITE else "b"


def to_fen(state: State) -> str:
    """Return the 6-field FEN of a State. The ep field is written whenever ep_square is set."""
    rows = []
    for rank in range(7, -1, -1):
        row, empty = "", 0
        for piece in state.board[rank * 8 : rank * 8 + 8]:
            if piece == EMPTY:
                empty += 1
            else:
                row += (str(empty) if empty else "") + piece
                empty = 0
        rows.append(row + (str(empty) if empty else ""))
    castling = "".join(r[0] for r in _RIGHTS if state.castling & r[1]) or "-"
    if state.ep_square is None:
        ep = "-"
    else:
        ep = square_name(state.ep_square)
    return (f"{'/'.join(rows)} {_side_letter(state.turn)} {castling} {ep} "
            f"{state.halfmove_clock} {state.fullmove_number}")
