# Written by: Mounir. Move ordering: TT move, MVV-LVA captures, promotions, killers, then the rest.
from __future__ import annotations

from typing import Final

from minimax_chess.core.types import BLACK_PIECES, EMPTY, PROMOTION_PIECES, Move, MoveFlag, State

# Victim and attacker values for MVV-LVA, keyed by lowercase piece letter (PNBRQK order: 1, 3, 3, 5, 9, 20).
_VALUE: Final[dict[str, int]] = {EMPTY: 0, **dict(zip(BLACK_PIECES, (1, 3, 3, 5, 9, 20), strict=True))}
_PAWN: Final[str] = BLACK_PIECES[0]
_QUEEN: Final[str] = PROMOTION_PIECES[0]
_CAPTURE_FLAGS: Final = frozenset((MoveFlag.CAPTURE, MoveFlag.EN_PASSANT, MoveFlag.PROMOTION_CAPTURE))


class KillerTable:
    """Remembers the 2 latest quiet killer moves per ply."""

    def __init__(self, max_ply: int = 64) -> None:
        """Create an empty table for plies 0..max_ply-1."""
        self._max_ply = max_ply
        self._slots: list[list[Move]] = [[] for _ in range(max_ply)]

    def add(self, ply: int, move: Move) -> None:
        """Remember a quiet move that caused a cutoff at ply (keeps the 2 latest, no duplicates)."""
        if not 0 <= ply < self._max_ply:
            return
        slot = self._slots[ply]
        if slot and slot[0] == move:
            return
        if move in slot:
            slot.remove(move)
        slot.insert(0, move)
        del slot[2:]

    def get(self, ply: int) -> tuple[Move | None, Move | None]:
        """Return the two killers at ply, newest first."""
        if not 0 <= ply < self._max_ply:
            return (None, None)
        slot = self._slots[ply]
        return (slot[0] if slot else None, slot[1] if len(slot) > 1 else None)

    def clear(self) -> None:
        """Forget every killer."""
        for slot in self._slots:
            slot.clear()


def is_capture(move: Move) -> bool:
    """Return True for CAPTURE, EN_PASSANT and PROMOTION_CAPTURE."""
    return move.flag in _CAPTURE_FLAGS


def mvv_lva_score(state: State, move: Move) -> int:
    """Return victim value * 10 - attacker value (higher is searched first). En passant victim is a pawn."""
    board = state.board
    victim = _VALUE[_PAWN] if move.flag is MoveFlag.EN_PASSANT else _VALUE[board[move.to_sq].lower()]
    return 10 * victim - _VALUE[board[move.from_sq].lower()]


def order_moves(state: State, moves: list[Move], tt_move: Move | None = None,
                killers: KillerTable | None = None, ply: int = 0) -> list[Move]:
    """Return a new list: tt_move, captures by MVV-LVA, quiet promotions (queen first), killers, the rest."""
    first: list[Move] = []
    captures: list[tuple[int, Move]] = []
    promotions: list[Move] = []
    quiet: list[Move] = []
    for m in moves:
        if tt_move is not None and m == tt_move and not first:
            first.append(m)
        elif m.flag in _CAPTURE_FLAGS:
            score = mvv_lva_score(state, m)
            if m.promotion == _QUEEN:
                score += 9
            captures.append((score, m))
        elif m.promotion is not None:
            promotions.append(m)
        else:
            quiet.append(m)
    captures.sort(key=lambda item: -item[0])  # stable: equal scores keep generation order
    promotions.sort(key=lambda m: PROMOTION_PIECES.index(m.promotion) if m.promotion else 0)
    killer_moves: list[Move] = []
    if killers is not None:
        for k in killers.get(ply):
            if k is not None and k in quiet and k not in killer_moves:
                killer_moves.append(k)
    rest = [m for m in quiet if m not in killer_moves] if killer_moves else quiet
    return first + [m for _, m in captures] + promotions + killer_moves + rest
