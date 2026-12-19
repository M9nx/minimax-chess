# Written by: Mohey. Match tool: plays a series between two UCI engines (for example "python uci.py" vs "stockfish").
# Legality and game end are judged with our own ChessGame; results go to a PGN file in results/ (ignored by git).
from __future__ import annotations

import argparse
import datetime
import pathlib
import queue
import shlex
import subprocess
import sys
import threading
import time
from dataclasses import dataclass

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))  # so `python tools/match.py` finds minimax_chess

from minimax_chess.core.game import ChessGame  # noqa: E402
from minimax_chess.core.types import FILES, START_FEN, WHITE, Color, Move, MoveFlag, State  # noqa: E402

MAX_PLIES = 300          # a game that lasts longer is adjudicated as a draw
REPLY_MARGIN = 5.0       # seconds beyond movetime before an engine counts as hung


class EngineError(RuntimeError):
    """An engine died, hung or did not speak UCI."""


def option_range(name: str, lines: list[str]) -> tuple[int, int] | None:
    """Return (min, max) from the engine's 'option name <name> type spin ... min N max M' line, or None if absent."""
    for line in lines:
        words = line.split()
        if words[:3] == ["option", "name", name] and "min" in words and "max" in words:
            try:
                return int(words[words.index("min") + 1]), int(words[words.index("max") + 1])
            except (ValueError, IndexError):
                return None
    return None


def clamp_option(name: str, value: str, lines: list[str]) -> str:
    """Return value clamped into the engine's declared range for UCI_Elo (Stockfish's minimum is 1320).

    Any other option, a non-number or an engine that declares no range comes back unchanged.
    """
    if name != "UCI_Elo" or not value.lstrip("-").isdigit():
        return value
    limits = option_range(name, lines)
    if limits is None:
        return value
    clamped = min(max(int(value), limits[0]), limits[1])
    if clamped != int(value):
        print(f"note: UCI_Elo {value} is outside the engine's range {limits[0]} to {limits[1]}; using {clamped}",
              file=sys.stderr)
    return str(clamped)


class Engine:
    """One UCI engine process: send lines, wait for a reply line that starts with a given word."""

    def __init__(self, command: str, options: list[str]) -> None:
        """Start command, run the uci handshake, send each 'Name=value' option as a setoption line."""
        self.command = command
        self.proc = subprocess.Popen(shlex.split(command), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.lines: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.send("uci")
        declared: list[str] = []
        self.wait("uciok", 30, declared)
        for option in options:
            name, _, value = option.partition("=")
            value = clamp_option(name, value, declared)
            self.send(f"setoption name {name} value {value}")
        self.send("isready")
        self.wait("readyok", 30)

    def _read(self) -> None:
        """Copy the engine's output lines into a queue; None marks the end of the stream."""
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self.lines.put(line.strip())
        self.lines.put(None)

    def send(self, text: str) -> None:
        """Write one command line to the engine."""
        assert self.proc.stdin is not None
        try:
            self.proc.stdin.write(text + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as err:
            raise EngineError(f"{self.command}: engine is gone ({err})") from err

    def wait(self, word: str, seconds: float, seen: list[str] | None = None) -> str:
        """Return the first output line that starts with word; every earlier line goes into seen if given.

        Raise EngineError on timeout or exit.
        """
        end = time.monotonic() + seconds
        while True:
            try:
                line = self.lines.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty as err:
                raise EngineError(f"{self.command}: no '{word}' within {seconds:.0f} s") from err
            if line is None:
                raise EngineError(f"{self.command}: engine exited")
            if line.startswith(word):
                return line
            if seen is not None:
                seen.append(line)

    def new_game(self) -> None:
        """Tell the engine a new game starts and wait until it is ready."""
        self.send("ucinewgame")
        self.send("isready")
        self.wait("readyok", 30)

    def best_move(self, moves: list[str], movetime_ms: int) -> str:
        """Return the engine's move (UCI text) after the given move list from the start position."""
        self.send("position startpos" + (" moves " + " ".join(moves) if moves else ""))
        self.send(f"go movetime {movetime_ms}")
        return self.wait("bestmove", movetime_ms / 1000 + REPLY_MARGIN).split()[1]

    def close(self) -> None:
        """Ask the engine to quit and stop the process."""
        try:
            self.send("quit")
            self.proc.wait(timeout=3)
        except (EngineError, subprocess.TimeoutExpired):
            self.proc.kill()


def san(game: ChessGame, before: State, move: Move, after: State) -> str:
    """Return a move in standard algebraic notation (for example Nf3, exd5, O-O, e8=Q+), asking only ChessGame."""
    if move.flag is MoveFlag.CASTLE_KING:
        text = "O-O"
    elif move.flag is MoveFlag.CASTLE_QUEEN:
        text = "O-O-O"
    else:
        piece = before.board[move.from_sq]
        kind = piece.upper()
        capture = move.flag in (MoveFlag.CAPTURE, MoveFlag.EN_PASSANT, MoveFlag.PROMOTION_CAPTURE)
        target = FILES[move.to_sq % 8] + str(move.to_sq // 8 + 1)
        if kind == "P":
            text = (FILES[move.from_sq % 8] + "x" if capture else "") + target
        else:
            rivals = [m for m in game.actions(before)
                      if m.to_sq == move.to_sq and m.from_sq != move.from_sq and before.board[m.from_sq] == piece]
            tag = ""
            if rivals:
                if all(m.from_sq % 8 != move.from_sq % 8 for m in rivals):
                    tag = FILES[move.from_sq % 8]
                elif all(m.from_sq // 8 != move.from_sq // 8 for m in rivals):
                    tag = str(move.from_sq // 8 + 1)
                else:
                    tag = FILES[move.from_sq % 8] + str(move.from_sq // 8 + 1)
            text = kind + tag + ("x" if capture else "") + target
        if move.promotion is not None:
            text += "=" + move.promotion.upper()
    outcome = game.outcome(after)
    if outcome is not None and outcome.reason == "checkmate":
        return text + "#"
    return text + ("+" if game.in_check(after) else "")


@dataclass
class GameRecord:
    """One finished game: who played White, the result from White's side and the SAN moves."""
    white: str
    black: str
    result: str          # "1-0", "0-1" or "1/2-1/2"
    reason: str
    sans: list[str]


def play_game(white: Engine, black: Engine, white_name: str, black_name: str, movetime_ms: int) -> GameRecord:
    """Play one game. An illegal move or a dead engine loses; MAX_PLIES without an end is a draw."""
    game = ChessGame(START_FEN)
    state = game.initial_state()
    white.new_game()
    black.new_game()
    moves: list[str] = []
    sans: list[str] = []

    def finish(result: str, reason: str) -> GameRecord:
        return GameRecord(white_name, black_name, result, reason, sans)

    while len(moves) < MAX_PLIES:
        outcome = game.outcome(state)
        if outcome is not None:
            if outcome.winner is None:
                return finish("1/2-1/2", outcome.reason)
            return finish("1-0" if outcome.winner is WHITE else "0-1", outcome.reason)
        side: Color = state.turn
        engine = white if side is WHITE else black
        lost = "0-1" if side is WHITE else "1-0"
        try:
            text = engine.best_move(moves, movetime_ms)
            move = game.uci_to_move(state, text)
        except EngineError as err:
            return finish(lost, f"engine failure: {err}")
        except ValueError as err:  # IllegalMoveError is a ValueError
            return finish(lost, f"illegal move {text}: {err}")
        after = game.result(state, move)
        sans.append(san(game, state, move, after))
        moves.append(text)
        state = after
    return finish("1/2-1/2", "move limit")


def to_pgn(record: GameRecord, number: int) -> str:
    """Return the game as PGN text (seven tag roster plus the moves)."""
    body = []
    for i, move in enumerate(record.sans):
        body.append(f"{i // 2 + 1}. {move}" if i % 2 == 0 else move)
    tags = [("Event", "minimax-chess match"), ("Site", "local"), ("Date", datetime.date.today().strftime("%Y.%m.%d")),
            ("Round", str(number)), ("White", record.white), ("Black", record.black), ("Result", record.result),
            ("Termination", record.reason)]
    head = "\n".join(f'[{k} "{v}"]' for k, v in tags)
    return f"{head}\n\n{' '.join(body)} {record.result}\n\n"


def main(argv: list[str] | None = None) -> int:
    """Play a series between two engines, save the PGN and print the score. Return 0, or 1 if an engine misbehaved."""
    p = argparse.ArgumentParser(description="Play a series between two UCI engines, alternating colours.")
    p.add_argument("--engine1", required=True, help='command of engine 1, for example "python uci.py"')
    p.add_argument("--engine2", required=True, help='command of engine 2, for example "stockfish"')
    p.add_argument("--name1", default=None, help="name used in the PGN (default: the command)")
    p.add_argument("--name2", default=None)
    p.add_argument("--opt1", action="append", default=[], metavar="NAME=VALUE", help="setoption for engine 1 (repeatable)")
    p.add_argument("--opt2", action="append", default=[], metavar="NAME=VALUE",
                   help="setoption for engine 2, for example UCI_LimitStrength=true and UCI_Elo=1500")
    p.add_argument("--games", type=int, default=20)
    p.add_argument("--movetime", type=int, default=1000, help="milliseconds per move")
    p.add_argument("--out", default=None, help="PGN file (default results/match-<time>.pgn)")
    args = p.parse_args(argv)
    name1, name2 = args.name1 or args.engine1, args.name2 or args.engine2
    out = pathlib.Path(args.out) if args.out else REPO / "results" / time.strftime("match-%Y%m%d-%H%M%S.pgn")
    out.parent.mkdir(parents=True, exist_ok=True)
    wins = draws = losses = 0
    failures = 0
    engines = (Engine(args.engine1, args.opt1), Engine(args.engine2, args.opt2))
    try:
        for n in range(1, args.games + 1):
            first_is_white = n % 2 == 1  # alternate colours
            white, black = (engines[0], engines[1]) if first_is_white else (engines[1], engines[0])
            w_name, b_name = (name1, name2) if first_is_white else (name2, name1)
            record = play_game(white, black, w_name, b_name, args.movetime)
            with out.open("a", encoding="utf-8") as handle:
                handle.write(to_pgn(record, n))
            if record.result == "1/2-1/2":
                draws += 1
            elif (record.result == "1-0") == first_is_white:
                wins += 1
            else:
                losses += 1
            if "illegal" in record.reason or "failure" in record.reason:
                failures += 1
            print(f"game {n}: {record.white} vs {record.black}  {record.result}  ({record.reason}, "
                  f"{len(record.sans)} plies)", flush=True)
    finally:
        for engine in engines:
            engine.close()
    total = wins + draws + losses
    score = wins + draws / 2
    print(f"{name1}: +{wins} ={draws} -{losses}  score {score:g}/{total}"
          f" ({100 * score / total if total else 0:.1f}%)  PGN: {out}")
    print(f"for an Elo estimate: python tools/rating.py --wins {wins} --draws {draws} --losses {losses} "
          f"--opponent-elo <rating of {name2}>")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
