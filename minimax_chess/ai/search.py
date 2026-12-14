# Written by: Mounir (Deadline and TimeUp by Yahia). Minimax with alpha-beta pruning and iterative deepening.
from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from minimax_chess.ai.evaluate import evaluate
from minimax_chess.ai.levels import Level
from minimax_chess.ai.tt import TranspositionTable
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import Color, Move, State

MATE: Final[int] = 100_000
INF: Final[int] = 1_000_000


class TimeUp(Exception):
    """Raised inside the search when the deadline has passed."""


class Deadline:
    """A wall-clock deadline measured with a monotonic clock."""

    def __init__(self, seconds: float, clock: Callable[[], float] = time.perf_counter) -> None:
        """Start a countdown of the given seconds on clock."""
        self._clock = clock
        self._end = clock() + seconds

    def expired(self) -> bool:
        """Return True once the time is up."""
        return self._clock() >= self._end

    def remaining(self) -> float:
        """Return the seconds left (negative after the deadline)."""
        return self._end - self._clock()


@dataclass(frozen=True, slots=True)
class SearchResult:
    """What a search returns."""
    move: Move | None
    score: int        # centipawns from the AI player's point of view
    depth: int        # last fully finished depth
    nodes: int
    elapsed: float    # seconds


class Searcher:
    """Iterative deepening alpha-beta search over a ChessGame."""

    def __init__(self, game: ChessGame, level: Level, tt: TranspositionTable | None = None,
                 rng: random.Random | None = None,
                 eval_fn: Callable[[State, Color], int] = evaluate,
                 clock: Callable[[], float] = time.perf_counter) -> None:
        """Create a searcher for game at the given level."""
        raise NotImplementedError("task #7")

    def search(self, state: State) -> SearchResult:
        """Return the SearchResult for the best move found within the level's limits."""
        raise NotImplementedError("task #7")

    def max_value(self, state: State, alpha: int, beta: int, depth: int) -> int:
        """Return the minimax value of state when the AI player is to move."""
        raise NotImplementedError("task #7")

    def min_value(self, state: State, alpha: int, beta: int, depth: int) -> int:
        """Return the minimax value of state when the opponent is to move."""
        raise NotImplementedError("task #7")


def alphabeta_search(game: ChessGame, state: State, level: Level,
                     tt: TranspositionTable | None = None,
                     rng: random.Random | None = None) -> SearchResult:
    """Return the SearchResult of one search from state at the given level."""
    raise NotImplementedError("task #7")
