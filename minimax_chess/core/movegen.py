# Written by: Mostafa. Pseudo-legal move generation and the move step.
from __future__ import annotations

from minimax_chess.core.board import (
    BISHOP_RAYS,
    KING_TARGETS,
    KNIGHT_TARGETS,
    PAWN_ATTACKS,
    ROOK_RAYS,
)
from minimax_chess.core.types import (
    A1,
    A8,
    BK,
    BLACK,
    BLACK_PIECES,
    BQ,
    C1,
    C8,
    E1,
    E8,
    EMPTY,
    G1,
    G8,
    H1,
    H8,
    PROMOTION_PIECES,
    WHITE,
    WHITE_PIECES,
    WK,
    WQ,
    Color,
    Move,
    MoveFlag,
    State,
)
from minimax_chess.core.zobrist import SIDE_KEY, castling_key, ep_key, piece_key

# Piece letters by index, taken from types.py: PNBRQK for White, pnbrqk for Black.
_PAWN, _KNIGHT, _BISHOP, _ROOK, _QUEEN, _KING = range(6)
_PIECES: tuple[str, str] = (WHITE_PIECES, BLACK_PIECES)

_CAPTURE_FLAGS = frozenset(
    (MoveFlag.CAPTURE, MoveFlag.EN_PASSANT, MoveFlag.PROMOTION, MoveFlag.PROMOTION_CAPTURE)
)

# Castling rights that survive a move touching this square (as from or to).
_CASTLE_KEEP: list[int] = [15] * 64
_CASTLE_KEEP[E1] = 15 & ~(WK | WQ)
_CASTLE_KEEP[H1] = 15 & ~WK
_CASTLE_KEEP[A1] = 15 & ~WQ
_CASTLE_KEEP[E8] = 15 & ~(BK | BQ)
_CASTLE_KEEP[H8] = 15 & ~BK
_CASTLE_KEEP[A8] = 15 & ~BQ

# Per colour: (right, king from, king to, rook from, squares that must be empty, flag).
_CASTLES: tuple[tuple[tuple[int, int, int, int, tuple[int, ...], MoveFlag], ...], ...] = (
    (
        (WK, E1, G1, H1, (E1 + 1, G1), MoveFlag.CASTLE_KING),
        (WQ, E1, C1, A1, (E1 - 1, C1, C1 - 1), MoveFlag.CASTLE_QUEEN),
    ),
    (
        (BK, E8, G8, H8, (E8 + 1, G8), MoveFlag.CASTLE_KING),
        (BQ, E8, C8, A8, (E8 - 1, C8, C8 - 1), MoveFlag.CASTLE_QUEEN),
    ),
)


def _attacked(board: tuple[str, ...], sq: int, by: Color) -> bool:
    """Return True if a piece of colour by attacks sq on board (private copy of the attack scan)."""
    p = _PIECES[by]
    pawn, knight, bishop, rook, queen, king = p
    for s in PAWN_ATTACKS[by.other()][sq]:
        if board[s] == pawn:
            return True
    for s in KNIGHT_TARGETS[sq]:
        if board[s] == knight:
            return True
    for s in KING_TARGETS[sq]:
        if board[s] == king:
            return True
    for ray in ROOK_RAYS[sq]:
        for s in ray:
            piece = board[s]
            if piece != EMPTY:
                if piece == rook or piece == queen:
                    return True
                break
    for ray in BISHOP_RAYS[sq]:
        for s in ray:
            piece = board[s]
            if piece != EMPTY:
                if piece == bishop or piece == queen:
                    return True
                break
    return False


def effective_ep(board: tuple[str, ...], turn: Color, ep_square: int | None) -> int | None:
    """Return ep_square if a pawn of the side to move can legally capture onto it, else None.

    This is the square that goes into the Zobrist hash. State.ep_square keeps the raw square.
    """
    if ep_square is None:
        return None
    own = _PIECES[turn]
    enemy_pawn = _PIECES[turn.other()][_PAWN]
    victim = ep_square - 8 if turn is WHITE else ep_square + 8
    if not 0 <= victim < 64 or board[victim] != enemy_pawn or board[ep_square] != EMPTY:
        return None
    king = own[_KING]
    if king not in board:
        return None
    for src in PAWN_ATTACKS[turn.other()][ep_square]:
        if board[src] != own[_PAWN]:
            continue
        after = list(board)
        after[src] = EMPTY
        after[victim] = EMPTY
        after[ep_square] = own[_PAWN]
        if not _attacked(tuple(after), after.index(king), turn.other()):
            return ep_square
    return None


def _generate(state: State, captures_only: bool) -> list[Move]:
    """Return the pseudo-legal moves, or only captures and promotions when captures_only is set."""
    board = state.board
    turn = state.turn
    own = _PIECES[turn]
    enemy = _PIECES[turn.other()]
    pawn, knight, bishop, rook, queen, king = own
    moves: list[Move] = []
    add = moves.append
    quiet, capture = MoveFlag.QUIET, MoveFlag.CAPTURE
    if turn is WHITE:
        fwd, start_rank, last_rank = 8, 1, 7
    else:
        fwd, start_rank, last_rank = -8, 6, 0
    attacks = PAWN_ATTACKS[turn]
    ep = state.ep_square

    for sq in range(64):
        piece = board[sq]
        if piece not in own:
            continue
        if piece == pawn:
            to = sq + fwd
            promoting = (to >> 3) == last_rank
            if board[to] == EMPTY:
                if promoting:
                    for promo in PROMOTION_PIECES:
                        add(Move(sq, to, promo, MoveFlag.PROMOTION))
                elif not captures_only:
                    add(Move(sq, to))
                    if (sq >> 3) == start_rank and board[to + fwd] == EMPTY:
                        add(Move(sq, to + fwd, None, MoveFlag.DOUBLE_PUSH))
            for to in attacks[sq]:
                target = board[to]
                if target in enemy:
                    if promoting:
                        for promo in PROMOTION_PIECES:
                            add(Move(sq, to, promo, MoveFlag.PROMOTION_CAPTURE))
                    else:
                        add(Move(sq, to, None, capture))
                elif to == ep and target == EMPTY and board[to - fwd] == enemy[_PAWN]:
                    add(Move(sq, to, None, MoveFlag.EN_PASSANT))
        elif piece == knight or piece == king:
            for to in (KNIGHT_TARGETS if piece == knight else KING_TARGETS)[sq]:
                target = board[to]
                if target == EMPTY:
                    if not captures_only:
                        add(Move(sq, to))
                elif target in enemy:
                    add(Move(sq, to, None, capture))
        else:
            rays: tuple[tuple[int, ...], ...]
            if piece == bishop:
                rays = BISHOP_RAYS[sq]
            elif piece == rook:
                rays = ROOK_RAYS[sq]
            else:
                rays = ROOK_RAYS[sq] + BISHOP_RAYS[sq]
            for ray in rays:
                for to in ray:
                    target = board[to]
                    if target == EMPTY:
                        if not captures_only:
                            add(Move(sq, to, None, quiet))
                        continue
                    if target in enemy:
                        add(Move(sq, to, None, capture))
                    break

    if not captures_only and state.castling:
        for right, k_from, k_to, r_from, empties, flag in _CASTLES[turn]:
            if (state.castling & right and board[k_from] == king and board[r_from] == rook
                    and all(board[s] == EMPTY for s in empties)):
                add(Move(k_from, k_to, None, flag))
    return moves


def pseudo_legal_moves(state: State) -> list[Move]:
    """Return every move the side to move could make if checks were ignored.

    Includes castling when the right is still held, the rook is on its corner and the
    squares between king and rook are empty. Attack checks happen in rules.py.
    """
    return _generate(state, False)


def pseudo_legal_captures(state: State) -> list[Move]:
    """Return only the captures (including en passant) and promotions from pseudo_legal_moves."""
    return [m for m in _generate(state, True) if m.flag in _CAPTURE_FLAGS]


def apply_move(state: State, move: Move) -> State:
    """Return the State after playing move. The move must come from pseudo_legal_moves(state).

    Updates the board, side to move, castling rights, ep_square, both clocks,
    king_squares, the Zobrist hash (incrementally) and history. Never checks legality.
    """
    board = list(state.board)
    turn = state.turn
    src, dst, flag = move.from_sq, move.to_sq, move.flag
    piece = board[src]
    captured = board[dst]
    h = state.zobrist ^ SIDE_KEY ^ piece_key(piece, src)
    h ^= ep_key(effective_ep(state.board, turn, state.ep_square))

    if flag is MoveFlag.EN_PASSANT:
        victim = dst - 8 if turn is WHITE else dst + 8
        h ^= piece_key(board[victim], victim)
        board[victim] = EMPTY
        captured = piece  # any non-EMPTY value: an en passant move is a capture for the clock
    elif captured != EMPTY:
        h ^= piece_key(captured, dst)

    placed = piece
    if move.promotion is not None:
        placed = move.promotion.upper() if turn is WHITE else move.promotion
    board[src] = EMPTY
    board[dst] = placed
    h ^= piece_key(placed, dst)

    if flag is MoveFlag.CASTLE_KING or flag is MoveFlag.CASTLE_QUEEN:
        r_from, r_to = (dst + 1, dst - 1) if flag is MoveFlag.CASTLE_KING else (dst - 2, dst + 1)
        rook = board[r_from]
        board[r_from] = EMPTY
        board[r_to] = rook
        h ^= piece_key(rook, r_from) ^ piece_key(rook, r_to)

    castling = state.castling & _CASTLE_KEEP[src] & _CASTLE_KEEP[dst]
    h ^= castling_key(state.castling) ^ castling_key(castling)

    ep_square = (src + dst) // 2 if flag is MoveFlag.DOUBLE_PUSH else None
    new_board = tuple(board)
    new_turn = turn.other()
    h ^= ep_key(effective_ep(new_board, new_turn, ep_square))

    kings = state.king_squares
    if piece == _PIECES[turn][_KING]:
        kings = (dst, kings[1]) if turn is WHITE else (kings[0], dst)

    if piece == _PIECES[turn][_PAWN] or captured != EMPTY:
        halfmove, history = 0, ()
    else:
        halfmove, history = state.halfmove_clock + 1, state.history + (state.zobrist,)

    return State(
        board=new_board,
        turn=new_turn,
        castling=castling,
        ep_square=ep_square,
        halfmove_clock=halfmove,
        fullmove_number=state.fullmove_number + (1 if turn is BLACK else 0),
        king_squares=kings,
        zobrist=h,
        history=history,
    )
