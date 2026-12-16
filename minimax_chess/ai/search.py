# Written by: Mounir (Deadline and TimeUp by Yahia). Minimax with alpha-beta pruning and iterative deepening.
from __future__ import annotations

import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from minimax_chess.ai.evaluate import evaluate
from minimax_chess.ai.levels import Level
from minimax_chess.ai.ordering import KillerTable, is_capture, order_moves
from minimax_chess.ai.tt import Bound, TranspositionTable
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import WHITE, Color, Move, State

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


_MATE_ZONE: Final[int] = MATE - 1000  # scores beyond this are forced mates
_CHECK_MASK: Final[int] = 63  # the deadline is checked when the node count is a multiple of 64
_MARGIN: Final[float] = 0.1  # stop this long before time_cap, because a node check, an unwind or a late check costs time
_MARGIN_SHARE: Final[float] = 0.1  # but never more than this share of a short cap


def _to_tt(v: int, ply: int) -> int:
    """Return v as a distance from the node itself, so a mate score does not depend on the ply it was found at."""
    if v > _MATE_ZONE:
        return v + ply
    if v < -_MATE_ZONE:
        return v - ply
    return v


def _from_tt(v: int, ply: int) -> int:
    """Return a stored mate score converted back to the current ply."""
    if v > _MATE_ZONE:
        return v - ply
    if v < -_MATE_ZONE:
        return v + ply
    return v


class Searcher:
    """Runs one alpha-beta search with iterative deepening for one AI player."""

    def __init__(self, game: ChessGame, level: Level, tt: TranspositionTable | None = None,
                 rng: random.Random | None = None,
                 eval_fn: Callable[[State, Color], int] = evaluate,
                 clock: Callable[[], float] = time.perf_counter) -> None:
        """Keep the game, level, TT, random generator, evaluation function and clock."""
        self.game = game
        self.level = level
        self.tt = tt
        self.rng = rng if rng is not None else random.Random()
        self.eval_fn = eval_fn
        self.clock = clock
        self.killers = KillerTable()
        self.nodes = 0
        self.root_depth = 0
        self.ai_player: Color = WHITE  # set again in search()
        self._deadline: Deadline | None = None
        self._check_time = False

    # ---- helpers -----------------------------------------------------------

    def _tick(self) -> None:
        """Count one node; every 64 nodes (from depth 2 on) raise TimeUp if the deadline has passed."""
        self.nodes += 1
        if self._check_time and (self.nodes & _CHECK_MASK) == 0 and self._deadline is not None and self._deadline.expired():
            raise TimeUp

    def _terminal_score(self, state: State, ply: int) -> int:
        """Return the score of a finished game from the AI player's view; a faster mate scores higher."""
        u = self.game.utility(state, self.ai_player)
        if u > 0:
            return MATE - ply
        if u < 0:
            return -(MATE - ply)
        return 0

    def _ordered(self, state: State, tt_move: Move | None, ply: int) -> list[Move]:
        """Return the legal moves, ordered only when the level asks for ordering."""
        moves = self.game.actions(state)
        if not self.level.use_ordering:
            return moves
        return order_moves(state, moves, tt_move, self.killers, ply)

    def _remember_killer(self, move: Move, ply: int) -> None:
        """Store a quiet move that caused a cutoff (only when ordering is on)."""
        if self.level.use_ordering and not is_capture(move):
            self.killers.add(ply, move)

    def _tt_probe(self, state: State, alpha: int, beta: int, depth: int, ply: int) -> tuple[Move | None, int | None]:
        """Return (move to try first, usable stored value or None) from the transposition table."""
        if self.tt is None:
            return None, None
        entry = self.tt.get(state.zobrist)
        if entry is None:
            return None, None
        if entry.depth >= depth:
            v = _from_tt(entry.value, ply)
            if entry.bound is Bound.EXACT:
                return entry.best_move, v
            if entry.bound is Bound.LOWER and v >= beta:
                return entry.best_move, v
            if entry.bound is Bound.UPPER and v <= alpha:
                return entry.best_move, v
        return entry.best_move, None

    def _tt_store(self, state: State, depth: int, v: int, bound: Bound, best: Move | None, ply: int) -> None:
        """Store a node result in the transposition table, if there is one."""
        if self.tt is not None:
            self.tt.store(state.zobrist, depth, _to_tt(v, ply), bound, best)

    # ---- the classic pair --------------------------------------------------

    def max_value(self, state: State, alpha: int, beta: int, depth: int) -> int:
        """Return the minimax value of state when the AI player is to move."""
        self._tick()
        ply = self.root_depth - depth
        if self.game.terminal_test(state):  # terminal test before depth test
            return self._terminal_score(state, ply)
        if depth == 0:
            return self.eval_fn(state, self.ai_player)
        tt_move, hit = self._tt_probe(state, alpha, beta, depth, ply)
        if hit is not None:
            return hit
        alpha0 = alpha
        v, best = -INF, None
        for a in self._ordered(state, tt_move, ply):
            v2 = self.min_value(self.game.result(state, a), alpha, beta, depth - 1)
            if v2 > v:
                v, best = v2, a
            if v >= beta:  # the one pruning test
                self._remember_killer(a, ply)
                self._tt_store(state, depth, v, Bound.LOWER, best, ply)
                return v
            alpha = max(alpha, v)
        self._tt_store(state, depth, v, Bound.EXACT if v > alpha0 else Bound.UPPER, best, ply)
        return v

    def min_value(self, state: State, alpha: int, beta: int, depth: int) -> int:
        """Return the minimax value of state when the opponent is to move."""
        self._tick()
        ply = self.root_depth - depth
        if self.game.terminal_test(state):
            return self._terminal_score(state, ply)
        if depth == 0:
            return self.eval_fn(state, self.ai_player)
        tt_move, hit = self._tt_probe(state, alpha, beta, depth, ply)
        if hit is not None:
            return hit
        beta0 = beta
        v, best = INF, None
        for a in self._ordered(state, tt_move, ply):
            v2 = self.max_value(self.game.result(state, a), alpha, beta, depth - 1)
            if v2 < v:
                v, best = v2, a
            if v <= alpha:  # the one pruning test
                self._remember_killer(a, ply)
                self._tt_store(state, depth, v, Bound.UPPER, best, ply)
                return v
            beta = min(beta, v)
        self._tt_store(state, depth, v, Bound.EXACT if v < beta0 else Bound.LOWER, best, ply)
        return v

    # ---- iterative deepening ----------------------------------------------

    def _search_root(self, state: State, depth: int, first: Move) -> tuple[Move, int, list[tuple[Move, int]]]:
        """Search every root move to depth; return (best move, its value, every (move, value))."""
        self.root_depth = depth
        moves = self._ordered(state, None, 0)
        if first in moves:  # the best move of the previous depth goes first
            moves.remove(first)
            moves.insert(0, first)
        full_window = self.level.random_margin > 0  # Easy needs a true score for every move
        alpha, best, best_v = -INF, moves[0], -INF
        scored: list[tuple[Move, int]] = []
        for a in moves:
            v = self.min_value(self.game.result(state, a), -INF if full_window else alpha, INF, depth - 1)
            scored.append((a, v))
            if v > best_v:
                best, best_v = a, v
            alpha = max(alpha, best_v)
        return best, best_v, scored

    def search(self, state: State) -> SearchResult:
        """Return the move to play in state, with score, finished depth, nodes and time."""
        start = self.clock()
        self.ai_player = self.game.player(state)
        self.nodes = 0
        self.killers.clear()
        cap = self.level.time_cap
        self._deadline = Deadline(max(0.0, cap - min(_MARGIN, _MARGIN_SHARE * cap)), self.clock)
        moves = self.game.actions(state)
        if not moves:
            return SearchResult(None, 0, 0, 0, self.clock() - start)
        best, best_v, scored, finished = moves[0], 0, [], 0
        last_took = 0.0  # how long the previous depth took
        for depth in range(1, self.level.max_depth + 1):
            left = self._deadline.remaining()
            if depth > 2 and 0 < left < last_took:
                break  # each depth costs more than the one before, so this one cannot finish in the time left
            self._check_time = depth > 1  # depth 1 always finishes, so a move always exists
            depth_start = self.clock()
            try:
                m, v, sc = self._search_root(state, depth, best)
            except TimeUp:
                break  # drop the unfinished depth
            best, best_v, scored, finished = m, v, sc, depth
            last_took = self.clock() - depth_start
            if abs(best_v) >= _MATE_ZONE or len(moves) == 1:
                break  # a forced mate was found, or there is nothing to choose
        if self.level.random_margin > 0 and scored:
            ok = [a for a, v in scored if v >= best_v - self.level.random_margin]
            best = self.rng.choice(ok)
        return SearchResult(best, best_v, finished, self.nodes, self.clock() - start)


def alphabeta_search(game: ChessGame, state: State, level: Level,
                     tt: TranspositionTable | None = None,
                     rng: random.Random | None = None) -> SearchResult:
    """Return the AI's move for state at this level. A thin wrapper around Searcher.search."""
    return Searcher(game, level, tt, rng if rng is not None else random.Random()).search(state)
