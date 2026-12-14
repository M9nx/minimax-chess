# Written by: Mounir. ChessGame, the course game interface. The only entry point for ai/.
from __future__ import annotations

import re

from minimax_chess.core.board import parse_square, rank_of, square_name
from minimax_chess.core.fen import parse_fen, to_fen
from minimax_chess.core.movegen import apply_move, pseudo_legal_moves
from minimax_chess.core.rules import (
    in_check,
    is_attacked,
    is_fifty_move_draw,
    is_insufficient_material,
    is_threefold_repetition,
    legal_moves,
)
from minimax_chess.core.types import (
    BLACK,
    BLACK_PIECES,
    EMPTY,
    START_FEN,
    WHITE,
    WHITE_PIECES,
    Color,
    IllegalMoveError,
    Move,
    MoveFlag,
    Outcome,
    State,
)

_UCI = re.compile(r"[a-h][1-8][a-h][1-8][qrbn]?")
_CACHE_LIMIT = 50_000
_PAWN, _KNIGHT, _BISHOP, _ROOK, _QUEEN, _KING = BLACK_PIECES  # lowercase letters, in PNBRQK order
_NAMES = {_PAWN: "pawn", _KNIGHT: "knight", _BISHOP: "bishop", _ROOK: "rook", _QUEEN: "queen", _KING: "king"}


class ChessGame:
    """The course interface: initial_state, player, actions, result, terminal_test, utility."""

    def __init__(self, fen: str = START_FEN) -> None:
        """Parse fen once. Raise ValueError if it is malformed."""
        self._initial = parse_fen(fen)
        self._legal: dict[State, tuple[Move, ...]] = {}

    def initial_state(self) -> State:
        """Return the start State (the position given to __init__)."""
        return self._initial

    def player(self, s: State) -> Color:
        """Return the side to move."""
        return s.turn

    def actions(self, s: State) -> list[Move]:
        """Return a new list of every legal move in s."""
        return list(self._legal_moves(s))

    def result(self, s: State, a: Move) -> State:
        """Return the State after a. Raise IllegalMoveError if a is not legal in s. Never changes s."""
        if a not in self._legal_moves(s):
            raise IllegalMoveError(self._reason(s, a.from_sq, a.to_sq, a.promotion))
        return apply_move(s, a)

    def terminal_test(self, s: State) -> bool:
        """Return True on checkmate, stalemate, fifty-move, threefold or insufficient material."""
        return self._outcome(s) is not None

    def utility(self, s: State, p: Color) -> int:
        """Return +1 if p won, -1 if p lost, 0 for a draw. Raise ValueError if s is not terminal."""
        result = self._outcome(s)
        if result is None:
            raise ValueError("utility is only defined on terminal states")
        if result.winner is None:
            return 0
        return 1 if result.winner == p else -1

    def move_to_uci(self, a: Move) -> str:
        """Return the move in UCI form, for example 'e2e4' or 'e7e8q'."""
        return square_name(a.from_sq) + square_name(a.to_sq) + (a.promotion or "")

    def uci_to_move(self, s: State, txt: str) -> Move:
        """Return the legal Move in s written as txt. Raise IllegalMoveError with a reason if not legal."""
        text = txt.strip().lower()
        if not _UCI.fullmatch(text):
            raise IllegalMoveError("moves look like e2e4, or e7e8q to promote.")
        src, dst = parse_square(text[:2]), parse_square(text[2:4])
        promotion = text[4] if len(text) == 5 else None
        for m in self._legal_moves(s):
            if m.from_sq == src and m.to_sq == dst and m.promotion == promotion:
                return m
        raise IllegalMoveError(self._reason(s, src, dst, promotion))

    def in_check(self, s: State) -> bool:
        """Return True if the side to move is in check."""
        return in_check(s)

    def outcome(self, s: State) -> Outcome | None:
        """Return the Outcome of a finished game, or None while it is going."""
        return self._outcome(s)

    def to_fen(self, s: State) -> str:
        """Return the FEN of s."""
        return to_fen(s)

    # ---- private helpers -------------------------------------------------

    def _legal_moves(self, s: State) -> tuple[Move, ...]:
        """Return the legal moves of s, generating them once per State."""
        moves = self._legal.get(s)
        if moves is None:
            if len(self._legal) >= _CACHE_LIMIT:
                self._legal.clear()
            moves = tuple(legal_moves(s))
            self._legal[s] = moves
        return moves

    def _outcome(self, s: State) -> Outcome | None:
        """Return the Outcome of s using the cached legal moves (same order as rules.outcome)."""
        if not self._legal_moves(s):
            if in_check(s):
                return Outcome(s.turn.other(), "checkmate")
            return Outcome(None, "stalemate")
        if is_fifty_move_draw(s):
            return Outcome(None, "fifty-move")
        if is_threefold_repetition(s):
            return Outcome(None, "threefold")
        if is_insufficient_material(s):
            return Outcome(None, "insufficient-material")
        return None

    def _reason(self, s: State, src: int, dst: int, promotion: str | None) -> str:
        """Return a short lowercase sentence saying why moving src to dst is not legal in s."""
        piece = s.board[src]
        src_name, dst_name = square_name(src), square_name(dst)
        if piece == EMPTY:
            return f"there is no piece on {src_name}."
        owner = WHITE if piece in WHITE_PIECES else BLACK
        if owner != s.turn:
            return f"the piece on {src_name} is {'White' if owner is WHITE else 'Black'}'s."
        candidates = [m for m in pseudo_legal_moves(s) if m.from_sq == src and m.to_sq == dst]
        if any(m.promotion is not None for m in candidates) and promotion is None:
            return f"add the piece to promote to, for example {src_name}{dst_name}q."
        exact = [m for m in candidates if m.promotion == promotion]
        if exact:
            move = exact[0]
            if move in self._legal_moves(s):
                return "that move is not a legal move here."
            if move.flag in (MoveFlag.CASTLE_KING, MoveFlag.CASTLE_QUEEN) and (
                in_check(s) or is_attacked(s.board, (src + dst) // 2, s.turn.other())
            ):
                return "you can't castle out of or through check."
            return "that move would leave your king in check."
        kind = piece.lower()
        if kind == _PAWN and rank_of(dst) in (0, 7) and promotion is not None and candidates:
            return f"the pawn can't move from {src_name} to {dst_name} with that promotion."
        return f"the {_NAMES[kind]} can't move from {src_name} to {dst_name}."
