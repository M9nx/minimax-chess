# Written by: Mohey. Toy games with the same method names as ChessGame, for testing the search without chess.
from __future__ import annotations

from dataclasses import dataclass

from minimax_chess.core.types import BLACK, WHITE, Color, Move


@dataclass(frozen=True, slots=True)
class ToyState:
    """A node of a toy game: the moves played so far and the side to move."""
    path: tuple[int, ...]
    turn: Color
    zobrist: int


class TreeGame:
    """The textbook 2-ply tree. With max depth 2 the minimax value is 3 and the best move is a1.

    Root moves a1, a2, a3 (Move(0, 1..3)) lead to B, C, D; each has three replies leading to leaves
    with values B: 3, 12, 8; C: 2, 4, 6; D: 14, 5, 2. Leaves are not terminal: use eval_fn to score them.
    Inner nodes score 0. Alpha-beta in this order evaluates 7 leaves, not 9.
    """

    LEAVES: tuple[tuple[int, ...], ...] = ((3, 12, 8), (2, 4, 6), (14, 5, 2))

    def initial_state(self) -> ToyState:
        """Return the root."""
        return ToyState((), WHITE, 1)

    def player(self, s: ToyState) -> Color:
        """Return the side to move."""
        return s.turn

    def actions(self, s: ToyState) -> list[Move]:
        """Return the moves from s (none at a leaf)."""
        return [Move(0, i) for i in (1, 2, 3)] if len(s.path) < 2 else []

    def result(self, s: ToyState, a: Move) -> ToyState:
        """Return the child of s after move a."""
        path = s.path + (a.to_sq,)
        return ToyState(path, s.turn.other(), hash(path) & 0xFFFFFFFFFFFF)

    def terminal_test(self, s: ToyState) -> bool:
        """Return False: leaves are scored by eval_fn, not by utility."""
        return False

    def utility(self, s: ToyState, p: Color) -> int:
        """Return 0: no state is terminal."""
        return 0

    def eval_fn(self, s: ToyState, player: Color) -> int:
        """Return the leaf value from player's point of view (White is the maximiser); inner nodes score 0."""
        if len(s.path) < 2:
            return 0
        value = self.LEAVES[s.path[0] - 1][s.path[1] - 1]
        return value if player is WHITE else -value


class WideGame:
    """Every state has 30 moves forever and eval_fn returns a fixed number. Used to test the time cap."""

    MOVES = 30

    def initial_state(self) -> ToyState:
        """Return the root."""
        return ToyState((), WHITE, 1)

    def player(self, s: ToyState) -> Color:
        """Return the side to move."""
        return s.turn

    def actions(self, s: ToyState) -> list[Move]:
        """Return 30 moves."""
        return [Move(0, i + 1) for i in range(self.MOVES)]

    def result(self, s: ToyState, a: Move) -> ToyState:
        """Return the child of s after move a."""
        path = s.path + (a.to_sq,)
        return ToyState(path, BLACK if s.turn is WHITE else WHITE, hash(path) & 0xFFFFFFFFFFFF)

    def terminal_test(self, s: ToyState) -> bool:
        """Return False: the game never ends."""
        return False

    def utility(self, s: ToyState, p: Color) -> int:
        """Return 0: no state is terminal."""
        return 0

    def eval_fn(self, s: ToyState, player: Color) -> int:
        """Return a fixed score."""
        return 7
