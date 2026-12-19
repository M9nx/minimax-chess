# Written by: Mohey. Optional UCI adapter so the engine can be rated in an arena (Stockfish at fixed strengths).
# Only ChessGame, alphabeta_search, the HARD preset and TranspositionTable do the work; the game rules stay in core/.
from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from minimax_chess.ai.levels import HARD, Level
from minimax_chess.ai.search import alphabeta_search
from minimax_chess.ai.tt import TranspositionTable
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import START_FEN, WHITE, IllegalMoveError, State

MAX_SECONDS = HARD.time_cap     # no answer takes longer than the Hard preset's cap (2.0 s)
MIN_SECONDS = 0.05              # a floor, so a nearly empty clock still gets a real search
CLOCK_SHARE = 30                # spend one thirtieth of the remaining clock on a move


@dataclass
class UciContext:
    """What the adapter remembers between commands: the game, the current position and the transposition table."""
    game: ChessGame = field(default_factory=ChessGame)
    state: State = field(default_factory=lambda: ChessGame().initial_state())
    tt: TranspositionTable = field(default_factory=TranspositionTable)


def _set_position(args: list[str], ctx: UciContext) -> None:
    """Rebuild ctx from 'startpos [moves ...]' or 'fen <six fields> [moves ...]'. Keep the old position if anything is bad."""
    if "moves" in args:
        cut = args.index("moves")
        head, moves = args[:cut], args[cut + 1:]
    else:
        head, moves = args, []
    if head[:1] == ["startpos"]:
        fen = START_FEN
    elif head[:1] == ["fen"] and len(head) > 1:
        fen = " ".join(head[1:])
    else:
        return
    try:
        game = ChessGame(fen)
        state = game.initial_state()
        for text in moves:
            state = game.result(state, game.uci_to_move(state, text))
    except (ValueError, IllegalMoveError):  # a bad FEN or an illegal move: ignore the whole command
        return
    ctx.game, ctx.state = game, state


def _level_for(args: list[str], ctx: UciContext) -> Level:
    """Return the Hard preset adjusted by the go arguments: movetime, wtime/btime or depth."""
    values: dict[str, int] = {}
    for i, word in enumerate(args[:-1]):
        if word in ("movetime", "wtime", "btime", "depth") and args[i + 1].lstrip("-").isdigit():
            values[word] = int(args[i + 1])
    level = HARD
    if "depth" in values:
        level = replace(level, max_depth=max(1, values["depth"]))
    if "movetime" in values:
        seconds = values["movetime"] / 1000
    else:
        clock = values.get("wtime" if ctx.state.turn is WHITE else "btime")
        seconds = clock / 1000 / CLOCK_SHARE if clock is not None else MAX_SECONDS
    if "movetime" in values or "wtime" in values or "btime" in values:
        level = replace(level, time_cap=max(MIN_SECONDS, min(seconds, MAX_SECONDS)))
    return level


def handle(line: str, ctx: UciContext, out: Callable[[str], None]) -> bool:
    """Process one UCI command, write replies with out, return False on 'quit'."""
    words = line.split()
    if not words:
        return True
    command, args = words[0], words[1:]
    if command == "uci":
        out("id name minimax-chess")
        out("id author Mounir, Hisham, Yahia, Mostafa and Mohey")
        out("uciok")
    elif command == "isready":
        out("readyok")
    elif command == "ucinewgame":
        ctx.tt.clear()
    elif command == "position":
        _set_position(args, ctx)
    elif command == "go":
        result = alphabeta_search(ctx.game, ctx.state, _level_for(args, ctx), tt=ctx.tt)
        out(f"bestmove {ctx.game.move_to_uci(result.move)}" if result.move is not None else "bestmove 0000")
    elif command == "quit":
        return False
    return True  # setoption and anything unknown are ignored


def main() -> int:
    """Read commands from stdin until 'quit'. Return 0."""
    ctx = UciContext()

    def out(text: str) -> None:
        print(text, flush=True)

    for line in sys.stdin:
        if not handle(line, ctx, out):
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
