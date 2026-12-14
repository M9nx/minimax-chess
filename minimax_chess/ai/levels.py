# Written by: Mostafa. Difficulty presets (plain data).
from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True, slots=True)
class Level:
    """One difficulty preset for the search."""
    name: str            # "Easy", "Medium", "Hard"
    max_depth: int       # deepest iterative deepening depth
    time_cap: float      # seconds per move
    use_ordering: bool
    use_tt: bool
    random_margin: int   # centipawns; 0 means always play the best move


EASY: Final = Level("Easy", 2, 0.5, False, False, 50)
"""Easy: depth 2, 0.5 s per move, no move ordering, no transposition table, plays any move within 50 centipawns of the best."""
MEDIUM: Final = Level("Medium", 3, 1.0, True, False, 0)
"""Medium: depth 3, 1 s per move, move ordering on, no transposition table, always the best move."""
HARD: Final = Level("Hard", 5, 2.0, True, True, 0)
"""Hard: depth 5, 2 s per move, move ordering and transposition table on, always the best move."""
LEVELS: Final[dict[str, Level]] = {"easy": EASY, "medium": MEDIUM, "hard": HARD}
