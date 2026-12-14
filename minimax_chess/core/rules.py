# Written by: Mounir. Attack detection, the legal move filter, check, mate and draw rules.
from __future__ import annotations

from minimax_chess.core.board import (
    BISHOP_RAYS,
    KING_TARGETS,
    KNIGHT_TARGETS,
    PAWN_ATTACKS,
    ROOK_RAYS,
    file_of,
    rank_of,
)
from minimax_chess.core.movegen import apply_move, pseudo_legal_moves
from minimax_chess.core.types import (
    BLACK_PIECES,
    EMPTY,
    WHITE_PIECES,
    Color,
    Move,
    MoveFlag,
    Outcome,
    State,
)

_PIECES: tuple[str, str] = (WHITE_PIECES, BLACK_PIECES)
_PAWN, _KNIGHT, _BISHOP, _ROOK, _QUEEN, _KING = range(6)  # indexes into the PNBRQK / pnbrqk strings
_CASTLE_FLAGS = (MoveFlag.CASTLE_KING, MoveFlag.CASTLE_QUEEN)

def is_attacked(board: tuple[str, ...], sq: int, by_color: Color) -> bool:
    """Return True if any piece of by_color attacks square sq on this board."""
    pawn, knight, bishop, rook, queen, king = _PIECES[by_color]
    # A pawn of by_color attacks sq if it stands where a pawn of the other colour on sq would attack.
    for t in PAWN_ATTACKS[by_color.other()][sq]:
        if board[t] == pawn:
            return True
    for t in KNIGHT_TARGETS[sq]:
        if board[t] == knight:
            return True
    for t in KING_TARGETS[sq]:
        if board[t] == king:
            return True
    for ray in ROOK_RAYS[sq]:
        for t in ray:
            p = board[t]
            if p != EMPTY:
                if p == rook or p == queen:
                    return True
                break
    for ray in BISHOP_RAYS[sq]:
        for t in ray:
            p = board[t]
            if p != EMPTY:
                if p == bishop or p == queen:
                    return True
                break
    return False

def in_check(state: State, color: Color | None = None) -> bool:
    """Return True if color's king is attacked. color defaults to the side to move."""
    color = state.turn if color is None else color
    return is_attacked(state.board, state.king_squares[color], color.other())

def legal_moves(state: State) -> list[Move]:
    """Return every fully legal move for the side to move, in generation order."""
    us, them = state.turn, state.turn.other()
    board = state.board
    checked: bool | None = None  # computed lazily, only when a castling move appears
    out: list[Move] = []
    for m in pseudo_legal_moves(state):
        if m.flag in _CASTLE_FLAGS:
            if checked is None:
                checked = in_check(state)
            if checked:
                continue
            passed = (m.from_sq + m.to_sq) // 2  # f1/d1 or f8/d8
            if is_attacked(board, passed, them):
                continue
        nxt = apply_move(state, m)
        if not is_attacked(nxt.board, nxt.king_squares[us], them):
            out.append(m)
    return out

def is_legal(state: State, move: Move) -> bool:
    """Return True if move is one of legal_moves(state)."""
    return move in legal_moves(state)

def is_fifty_move_draw(state: State) -> bool:
    """Return True if halfmove_clock >= 100."""
    return state.halfmove_clock >= 100

def is_threefold_repetition(state: State) -> bool:
    """Return True if the current position has occurred at least twice before (hash count in history)."""
    return state.history.count(state.zobrist) >= 2

def is_insufficient_material(state: State) -> bool:
    """Return True for K vs K, K+B vs K, K+N vs K, and only bishops all on one square colour."""
    bishops = (WHITE_PIECES[_BISHOP], BLACK_PIECES[_BISHOP])
    knights = (WHITE_PIECES[_KNIGHT], BLACK_PIECES[_KNIGHT])
    kings = (WHITE_PIECES[_KING], BLACK_PIECES[_KING])
    minors: list[tuple[str, int]] = []
    for sq, p in enumerate(state.board):
        if p == EMPTY or p in kings:
            continue
        if p not in bishops and p not in knights:
            return False  # a pawn, rook or queen can still mate
        minors.append((p, sq))
    if len(minors) <= 1:
        return True
    if all(p in bishops for p, _ in minors):
        return len({(file_of(sq) + rank_of(sq)) % 2 for _, sq in minors}) == 1
    return False

def outcome(state: State) -> Outcome | None:
    """Return how the game ended, or None if it is still going.

    Order: checkmate, stalemate, fifty-move, threefold, insufficient material.
    """
    return outcome_with_moves(state, legal_moves(state))

def outcome_with_moves(state: State, moves: list[Move] | tuple[Move, ...]) -> Outcome | None:
    """Return the same result as outcome(state) when the legal moves are already known."""
    if not moves:
        if in_check(state):
            return Outcome(state.turn.other(), "checkmate")
        return Outcome(None, "stalemate")
    if is_fifty_move_draw(state):
        return Outcome(None, "fifty-move")
    if is_threefold_repetition(state):
        return Outcome(None, "threefold")
    if is_insufficient_material(state):
        return Outcome(None, "insufficient-material")
    return None
