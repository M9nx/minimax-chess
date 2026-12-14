# Written by: Hisham. Shared test helpers: perft table, perft and divide (ours and python-chess), skip guards.
from __future__ import annotations

import pathlib
from collections.abc import Callable

import chess

from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import START_FEN, State
from minimax_chess.core.zobrist import hash_position

DATA = pathlib.Path(__file__).resolve().parent / "data"
ZOBRIST_SKIP_REASON = "waiting on task #3 (real Zobrist keys)"


def load_perft_table() -> list[tuple[str, str, list[int]]]:
    """Return (name, fen, counts by depth starting at 1) from tests/data/perft.txt."""
    rows: list[tuple[str, str, list[int]]] = []
    for line in (DATA / "perft.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, fen, counts = (part.strip() for part in line.split(";"))
        rows.append((name, fen, [int(c) for c in counts.split()]))
    return rows


def perft(game: ChessGame, state: State, depth: int) -> int:
    """Return the number of leaf positions after exactly depth plies (never stops at terminal_test)."""
    if depth == 0:
        return 1
    return sum(perft(game, game.result(state, a), depth - 1) for a in game.actions(state))


def divide(game: ChessGame, state: State, depth: int) -> dict[str, int]:
    """Return the perft count under each first move, keyed by UCI text."""
    return {game.move_to_uci(a): perft(game, game.result(state, a), depth - 1) for a in game.actions(state)}


def _oracle_perft(board: chess.Board, depth: int) -> int:
    """Return the python-chess perft count of board."""
    if depth == 0:
        return 1
    total = 0
    for move in list(board.legal_moves):
        board.push(move)
        total += _oracle_perft(board, depth - 1)
        board.pop()
    return total


def oracle_divide(fen: str, depth: int) -> dict[str, int]:
    """Return the same divide computed with python-chess (tests only)."""
    board = chess.Board(fen)
    out: dict[str, int] = {}
    for move in list(board.legal_moves):
        board.push(move)
        out[move.uci()] = _oracle_perft(board, depth - 1)
        board.pop()
    return out


def implemented(fn: Callable[[], object]) -> bool:
    """Return False if calling fn raises NotImplementedError, so tests can skip until a module lands."""
    try:
        fn()
    except NotImplementedError:
        return False
    return True


def zobrist_is_real() -> bool:
    """Return True once zobrist.py has real keys (the kickoff stub hashes every position to 0)."""
    game = ChessGame(START_FEN)
    s = game.initial_state()
    return hash_position(s.board, s.turn, s.castling, s.ep_square) != 0


def describe_divide_diff(ours: dict[str, int], theirs: dict[str, int]) -> str:
    """Return a readable list of the first moves where the two divides differ."""
    lines = []
    for move in sorted(set(ours) | set(theirs)):
        a, b = ours.get(move), theirs.get(move)
        if a != b:
            lines.append(f"  {move}: ours {a}, python-chess {b}")
    return "\n".join(lines) if lines else "  (divides agree; the difference is deeper)"
