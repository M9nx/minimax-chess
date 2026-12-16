# Written by: Yahia. Rating tool: estimates Elo from a match score against an opponent of known rating.
# Elo expects score s = 1 / (1 + 10 ** (-D / 400)) for a rating difference D, so D = -400 * log10(1 / s - 1).
from __future__ import annotations

import argparse
import math
import pathlib
import re
import sys


def elo_difference(score: float) -> float:
    """Return the rating difference D (in Elo) that gives the expected score, a fraction strictly between 0 and 1."""
    return -400 * math.log10(1 / score - 1)


def estimate(wins: int, draws: int, losses: int, opponent_elo: float) -> tuple[float, float]:
    """Return (rating estimate, 95% error margin in Elo) for the player who scored wins/draws/losses.

    A score of 0 or 100% is nudged by half a game, because the formula gives minus or plus infinity there.
    The margin comes from the normal approximation of the score's standard error.
    """
    n = wins + draws + losses
    if n == 0:
        raise ValueError("no games")
    score = (wins + draws / 2) / n
    score = min(max(score, 0.5 / n), 1 - 0.5 / n)
    mean_sq = (wins + draws / 4) / n  # mean of the squared per-game scores (1, 1/2, 0)
    variance = max(mean_sq - score * score, 1e-9)
    err = 1.96 * math.sqrt(variance / n)
    low, high = max(score - err, 0.5 / n / 10), min(score + err, 1 - 0.5 / n / 10)
    middle = opponent_elo + elo_difference(score)
    margin = (elo_difference(high) - elo_difference(low)) / 2
    return middle, margin


def count_from_pgn(path: pathlib.Path, name: str) -> tuple[int, int, int]:
    """Return (wins, draws, losses) of the player called name in a PGN file written by tools/match.py."""
    text = path.read_text(encoding="utf-8")
    wins = draws = losses = 0
    pattern = re.compile(r'\[White "(.*)"\]\n\[Black "(.*)"\]\n\[Result "(.*)"\]')
    for white, black, result in pattern.findall(text):
        if result == "1/2-1/2":
            draws += 1
        elif (result == "1-0" and white == name) or (result == "0-1" and black == name):
            wins += 1
        elif white == name or black == name:
            losses += 1
    return wins, draws, losses


def main(argv: list[str] | None = None) -> int:
    """Print the rating estimate for a score. Return 0, or 2 for bad arguments."""
    p = argparse.ArgumentParser(description="Estimate Elo from a match result against a known opponent rating.")
    p.add_argument("--wins", type=int, default=0)
    p.add_argument("--draws", type=int, default=0)
    p.add_argument("--losses", type=int, default=0)
    p.add_argument("--pgn", help="read the counts from a PGN made by tools/match.py (needs --name)")
    p.add_argument("--name", help="the player's name in the PGN")
    p.add_argument("--opponent-elo", type=float, required=True)
    args = p.parse_args(argv)
    wins, draws, losses = args.wins, args.draws, args.losses
    if args.pgn:
        if not args.name:
            print("--pgn needs --name", file=sys.stderr)
            return 2
        wins, draws, losses = count_from_pgn(pathlib.Path(args.pgn), args.name)
    try:
        rating, margin = estimate(wins, draws, losses, args.opponent_elo)
    except ValueError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    n = wins + draws + losses
    print(f"+{wins} ={draws} -{losses} over {n} games, score {(wins + draws / 2) / n:.3f}")
    print(f"estimated rating {rating:.0f} +/- {margin:.0f} (95%), against an opponent rated {args.opponent_elo:g}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
