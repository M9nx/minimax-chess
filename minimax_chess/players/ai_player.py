# Written by: Mohey. AI player that wraps the search.
from __future__ import annotations

import random

from minimax_chess.ai.levels import Level
from minimax_chess.ai.search import SearchResult, alphabeta_search
from minimax_chess.ai.tt import TranspositionTable
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import Move, State
from minimax_chess.players.base import Command, Player


class AIPlayer(Player):
    """A player that picks moves with alpha-beta search."""

    last_result: SearchResult | None

    def __init__(self, level: Level, name: str | None = None,
                 rng: random.Random | None = None) -> None:
        """Create an AI player at the given level, with its own transposition table when the level uses one."""
        self.level = level
        self.name = name if name is not None else "AI"
        self.rng = rng if rng is not None else random.Random()
        self.tt = TranspositionTable() if level.use_tt else None  # never shared with another player
        self.last_result = None

    def get_move(self, game: ChessGame, state: State) -> Move | Command:
        """Return the best Move the search finds (the game must not be over)."""
        result = alphabeta_search(game, state, self.level, self.tt, self.rng)
        self.last_result = result
        if result.move is None:
            raise ValueError("the AI was asked to move in a finished game")
        return result.move
