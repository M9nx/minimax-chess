# Written by: Hisham. Tests for the frozen value types and constants in core/types.py.
from __future__ import annotations

import dataclasses

import pytest

from minimax_chess.core.types import (
    A1,
    BK,
    BLACK,
    BQ,
    H8,
    START_FEN,
    WHITE,
    WK,
    WQ,
    IllegalMoveError,
    Move,
    MoveFlag,
    Outcome,
)


def test_color_other() -> None:
    assert WHITE.other() is BLACK
    assert BLACK.other() is WHITE


def test_square_constants() -> None:
    assert A1 == 0
    assert H8 == 63


def test_castling_bits() -> None:
    assert (WK, WQ, BK, BQ) == (1, 2, 4, 8)


def test_move_is_frozen_with_defaults() -> None:
    m = Move(12, 28)
    assert m.promotion is None and m.flag is MoveFlag.QUIET
    with pytest.raises(dataclasses.FrozenInstanceError):
        m.to_sq = 29  # type: ignore[misc]


def test_state_is_frozen() -> None:
    from minimax_chess.core.fen import parse_fen

    s = parse_fen(START_FEN)
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.turn = BLACK  # type: ignore[misc]


def test_outcome_fields() -> None:
    o = Outcome(WHITE, "checkmate")
    assert o.winner is WHITE and o.reason == "checkmate"


def test_illegal_move_error_keeps_reason() -> None:
    err = IllegalMoveError("the king can't move two squares forward.")
    assert err.reason == "the king can't move two squares forward."
    assert str(err) == err.reason
    assert isinstance(err, ValueError)
