# Written by: Mohey. AI player that wraps the search.
from __future__ import annotations

import random

from minimax_chess.ai.levels import Level
from minimax_chess.ai.search import SearchResult
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import Move, State
from minimax_chess.players.base import Command, Player


class AIPlayer(Player):
    """A player that picks moves with alpha-beta search."""

    last_result: SearchResult | None

    def __init__(self, level: Level, name: str | None = None,
                 rng: random.Random | None = None) -> None:
        """Create an AI player at the given level."""
        raise NotImplementedError("task #8")

    def get_move(self, game: ChessGame, state: State) -> Move | Command:
        """Return the best Move the search finds."""
        raise NotImplementedError("task #8")
