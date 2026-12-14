# Written by: Mostafa. Material plus tapered piece-square tables (PeSTO style).
from __future__ import annotations

from typing import Final

from minimax_chess.ai.pst import EG_TABLE, EG_VALUE, MAX_PHASE, MG_TABLE, MG_VALUE, PHASE_WEIGHT
from minimax_chess.core.types import BLACK_PIECES, EMPTY, WHITE, WHITE_PIECES, Color, State


def _build() -> dict[str, tuple[tuple[int, ...], tuple[int, ...], int]]:
    """Return, per piece letter, (middlegame scores, endgame scores, phase weight) for every square.

    Scores are signed from White's point of view (positive for White pieces, negative for Black),
    so evaluate needs no branch per piece. A White piece on sq reads the printed table at sq ^ 56,
    a Black piece at sq (the printed tables show rank 8 first).
    """
    table: dict[str, tuple[tuple[int, ...], tuple[int, ...], int]] = {
        EMPTY: ((0,) * 64, (0,) * 64, 0),
    }
    for white, black in zip(WHITE_PIECES, BLACK_PIECES, strict=True):
        t = black  # the lowercase letter is the key used in pst.py
        table[white] = (
            tuple(MG_VALUE[t] + MG_TABLE[t][sq ^ 56] for sq in range(64)),
            tuple(EG_VALUE[t] + EG_TABLE[t][sq ^ 56] for sq in range(64)),
            PHASE_WEIGHT[t],
        )
        table[black] = (
            tuple(-(MG_VALUE[t] + MG_TABLE[t][sq]) for sq in range(64)),
            tuple(-(EG_VALUE[t] + EG_TABLE[t][sq]) for sq in range(64)),
            PHASE_WEIGHT[t],
        )
    return table


_PIECE: Final = _build()


def game_phase(state: State) -> int:
    """Return the game phase from 0 (only kings and pawns) to 24 (all minor and major pieces), capped at 24."""
    phase = 0
    for piece in state.board:
        phase += _PIECE[piece][2]
    return min(phase, MAX_PHASE)


def evaluate(state: State, player: Color) -> int:
    """Return the static score of state in centipawns from player's point of view."""
    mg = eg = phase = 0
    piece_table = _PIECE
    for sq, piece in enumerate(state.board):
        entry = piece_table[piece]
        mg += entry[0][sq]
        eg += entry[1][sq]
        phase += entry[2]
    if phase > MAX_PHASE:
        phase = MAX_PHASE
    total = mg * phase + eg * (MAX_PHASE - phase)
    # Divide toward zero (not floor) so a mirrored position scores exactly the negative.
    score = total // MAX_PHASE if total >= 0 else -(-total // MAX_PHASE)  # White's score, computed once
    return score if player is WHITE else -score
