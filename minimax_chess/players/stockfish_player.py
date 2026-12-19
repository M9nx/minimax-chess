# Written by: Mounir. Stockfish player: talks UCI to an external Stockfish executable through subprocess.
# Stockfish (GPL-3.0) is never shipped or imported: the user installs it and the player finds it through
# STOCKFISH_PATH, the PATH, or a few common install folders. The handshake follows tools/match.py:
# uci / option lines / uciok, setoption, isready / readyok, then "go movetime" for every move.
from __future__ import annotations

import os
import queue
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Mapping, Sequence
from typing import Final

from minimax_chess.ai.search import MATE, SearchResult
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import IllegalMoveError, Move, State
from minimax_chess.players.base import Command, Player

ENV_VAR: Final[str] = "STOCKFISH_PATH"
MIN_ELO: Final[int] = 1320                 # Stockfish's lowest UCI_Elo, the setting the report rated against
DEFAULT_ELO: Final[int] = MIN_ELO
DEFAULT_MOVETIME_MS: Final[int] = 1000
_VENV_STOCKFISH: Final[str] = os.path.join(
    os.path.dirname(os.path.abspath(sys.executable)),
    "stockfish.exe" if os.name == "nt" else "stockfish",
)
COMMON_PATHS: Final[tuple[str, ...]] = (   # where packages or ./setup put it when that folder is not on the PATH
    _VENV_STOCKFISH,
    "/usr/games/stockfish",                # Debian and Ubuntu (apt install stockfish)
    "/opt/homebrew/bin/stockfish",         # Homebrew on Apple silicon
    "/usr/local/bin/stockfish",            # Homebrew on Intel, manual installs
)
INSTALL_HINT: Final[str] = (f"Install Stockfish (apt install stockfish, brew install stockfish, or stockfishchess.org) "
                            f"or set {ENV_VAR} to the Stockfish executable.")
HANDSHAKE_SECONDS: Final[float] = 10.0     # uciok and readyok must arrive within this
REPLY_MARGIN: Final[float] = 5.0           # seconds beyond movetime before the engine counts as hung
QUIT_SECONDS: Final[float] = 1.0           # how long close() waits after "quit", and again after terminate


class StockfishError(RuntimeError):
    """Stockfish could not be used: not found, not runnable, died, hung or did not speak UCI."""


class StockfishNotFoundError(StockfishError):
    """No Stockfish executable was found where STOCKFISH_PATH, the PATH or the common folders point."""


class StockfishNotExecutableError(StockfishNotFoundError):
    """A file was found, but it cannot be run (no execute permission, or not a program)."""


class StockfishCrashedError(StockfishError):
    """The Stockfish process exited while the player still needed it."""


def find_stockfish(env: Mapping[str, str] | None = None, common: Sequence[str] = COMMON_PATHS) -> str:
    """Return the path of the Stockfish executable to run.

    STOCKFISH_PATH wins when it is set (a path, or a command name looked up on the PATH); otherwise "stockfish" on
    the PATH, then the common folders. Raises StockfishNotFoundError (or StockfishNotExecutableError) with a hint.
    """
    env = os.environ if env is None else env
    search_path = env.get("PATH")
    configured = env.get(ENV_VAR, "").strip()
    if configured:
        path = os.path.expanduser(configured)
        if os.path.isfile(path):
            return _check_executable(path)
        found = shutil.which(path, path=search_path)
        if found is not None:
            return found
        raise StockfishNotFoundError(f"{ENV_VAR} is set to {configured!r}, but there is no such file. {INSTALL_HINT}")
    found = shutil.which("stockfish", path=search_path)
    if found is not None:
        return found
    for path in common:
        if os.path.isfile(path):
            return _check_executable(path)
    raise StockfishNotFoundError(f"Stockfish was not found on the PATH. {INSTALL_HINT}")


def _check_executable(path: str) -> str:
    """Return path if it may be executed, else raise StockfishNotExecutableError."""
    if not os.access(path, os.X_OK):
        raise StockfishNotExecutableError(f"{path} is not executable (chmod +x it, or point {ENV_VAR} elsewhere).")
    return path


def option_range(name: str, lines: Sequence[str]) -> tuple[int, int] | None:
    """Return (min, max) from the engine's 'option name <name> type spin ... min N max M' line, or None if absent."""
    for line in lines:
        words = line.split()
        if words[:3] == ["option", "name", name] and "min" in words and "max" in words:
            try:
                return int(words[words.index("min") + 1]), int(words[words.index("max") + 1])
            except (ValueError, IndexError):
                return None
    return None


def clamp_elo(requested: int, declared: Sequence[str]) -> int:
    """Return requested raised to MIN_ELO and clamped into the UCI_Elo range the engine declared (if it did)."""
    elo = max(int(requested), MIN_ELO)
    limits = option_range("UCI_Elo", declared)
    if limits is None:
        return elo
    low = max(limits[0], MIN_ELO)
    return min(max(elo, low), max(limits[1], low))


def parse_info(line: str) -> tuple[int | None, int | None, int | None]:
    """Return (depth, score, nodes) from one 'info ...' line; the score is in centipawns, a mate as MATE - plies."""
    words = line.split()
    score = None

    def number(key: str) -> int | None:
        if key in words[:-1]:
            try:
                return int(words[words.index(key) + 1])
            except ValueError:
                return None
        return None

    depth, nodes = number("depth"), number("nodes")
    if "score" in words[:-2]:
        kind, value = words[words.index("score") + 1], words[words.index("score") + 2]
        try:
            n = int(value)
        except ValueError:
            n = None
        if n is not None and kind == "cp":
            score = n
        elif n is not None and kind == "mate":   # "mate 3" = we mate in 3 moves (5 plies); "mate -3" = mated in 6 plies
            score = MATE - (2 * n - 1) if n > 0 else -(MATE - 2 * -n)
    return depth, score, nodes


class StockfishPlayer(Player):
    """A player that asks an external Stockfish process for its move, at a limited strength (UCI_Elo)."""

    last_result: SearchResult | None

    def __init__(self, elo: int = DEFAULT_ELO, movetime_ms: int = DEFAULT_MOVETIME_MS, path: str | None = None,
                 name: str = "Stockfish", threads: int = 1, handshake_seconds: float = HANDSHAKE_SECONDS,
                 reply_margin: float = REPLY_MARGIN) -> None:
        """Find Stockfish (path, else find_stockfish()), start it and configure UCI_LimitStrength and UCI_Elo.

        elo below MIN_ELO is raised to it, and then clamped into the range the engine declares; self.elo is the
        value actually sent. Raises a StockfishError subclass if the engine cannot be found, run or configured.
        """
        self.name = name
        self.requested_elo = elo
        self.elo = max(int(elo), MIN_ELO)
        self.movetime_ms = max(1, int(movetime_ms))
        self.threads = threads
        self.reply_margin = reply_margin
        self.last_result = None
        self.engine_name = "Stockfish"
        self.path = path if path is not None else find_stockfish()
        self._lines: queue.Queue[str | None] = queue.Queue()
        self._send_lock = threading.Lock()
        self._close_lock = threading.Lock()
        self._closed = False
        self.proc = self._spawn()
        try:
            self._handshake(handshake_seconds)
        except BaseException:
            self.close()
            raise

    # ---- process ---------------------------------------------------------------------------------------------
    def _spawn(self) -> subprocess.Popen[str]:
        """Start the executable with pipes, or raise a StockfishNotFoundError subclass that says why it failed."""
        if os.path.isdir(self.path):
            raise StockfishNotExecutableError(f"{self.path} is a folder, not the Stockfish executable.")
        try:
            proc = subprocess.Popen([self.path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, text=True, bufsize=1,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except FileNotFoundError as err:
            raise StockfishNotFoundError(f"{self.path} does not exist. {INSTALL_HINT}") from err
        except PermissionError as err:
            raise StockfishNotExecutableError(f"{self.path} is not executable ({err.strerror}).") from err
        except OSError as err:
            raise StockfishNotExecutableError(f"{self.path} cannot be run ({err.strerror or err}).") from err
        threading.Thread(target=self._read, args=(proc,), daemon=True).start()
        return proc

    def _read(self, proc: subprocess.Popen[str]) -> None:
        """Copy the engine's output lines into the queue; None marks the end of the stream."""
        assert proc.stdout is not None
        try:
            for line in proc.stdout:
                self._lines.put(line.strip())
        except (OSError, ValueError):
            pass
        finally:
            proc.stdout.close()
            self._lines.put(None)

    def _handshake(self, seconds: float) -> None:
        """Run uci (reading the declared options), set the strength options, start a new game, wait for readyok."""
        self._send("uci")
        declared: list[str] = []
        self._wait("uciok", seconds, declared)
        for line in declared:
            if line.startswith("id name "):
                self.engine_name = line[len("id name "):]
        self.elo = clamp_elo(self.requested_elo, declared)
        self._send(f"setoption name Threads value {self.threads}")
        self._send("setoption name UCI_LimitStrength value true")
        self._send(f"setoption name UCI_Elo value {self.elo}")
        self._send("ucinewgame")
        self._send("isready")
        self._wait("readyok", seconds)

    def _send(self, text: str) -> None:
        """Write one command line to the engine."""
        assert self.proc.stdin is not None
        try:
            with self._send_lock:
                self.proc.stdin.write(text + "\n")
                self.proc.stdin.flush()
        except (BrokenPipeError, OSError, ValueError) as err:
            raise self._crashed(f"could not send {text.split()[0]!r}") from err

    def _wait(self, word: str, seconds: float, seen: list[str] | None = None) -> str:
        """Return the first output line that starts with word; earlier lines go into seen if given.

        Raises StockfishCrashedError if the process exits, StockfishError if nothing arrives in time.
        """
        end = time.monotonic() + seconds
        while True:
            try:
                line = self._lines.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                raise StockfishError(f"{self.engine_name} did not answer {word!r} within {seconds:g} s.") from None
            if line is None:
                raise self._crashed(f"exited before {word!r}")
            if line.split(maxsplit=1)[:1] == [word]:
                return line
            if seen is not None:
                seen.append(line)

    def _crashed(self, what: str) -> StockfishCrashedError:
        """Return the error for an engine that is gone, with its exit code when it is known."""
        code = self.proc.poll()
        if code is None:
            try:
                code = self.proc.wait(timeout=0.2)
            except subprocess.TimeoutExpired:
                code = None
        tail = f" (exit code {code})" if code is not None else ""
        return StockfishCrashedError(f"{self.engine_name} {what}{tail}.")

    @property
    def closed(self) -> bool:
        """True once close() has run."""
        return self._closed

    # ---- player ----------------------------------------------------------------------------------------------
    def get_move(self, game: ChessGame, state: State) -> Move | Command:
        """Return Stockfish's move for state (sent as a FEN), or Command.QUIT once the player has been closed.

        Raises StockfishCrashedError if the process died, StockfishError for a hang or an illegal move.
        """
        if self._closed:
            return Command.QUIT
        t0 = time.monotonic()
        info: list[str] = []
        try:
            self._send(f"position fen {game.to_fen(state)}")
            self._send(f"go movetime {self.movetime_ms}")
            reply = self._wait("bestmove", self.movetime_ms / 1000 + self.reply_margin, info)
        except StockfishError:
            if self._closed:   # close() was called while it thought: the game was left, not a crash
                return Command.QUIT
            raise
        if self._closed:   # Stockfish answers "quit" during a search with a last bestmove; the game is gone
            return Command.QUIT
        words = reply.split()
        text = words[1] if len(words) > 1 else ""
        try:
            move = game.uci_to_move(state, text)
        except (IllegalMoveError, ValueError) as err:
            raise StockfishError(f"{self.engine_name} answered an illegal move {text!r}: {err}") from err
        depth, score, nodes = 0, 0, 0
        for line in info:   # the last info line that carries each value is the deepest one
            if line.startswith("info "):
                d, s, n = parse_info(line)
                depth = d if d is not None else depth
                score = s if s is not None else score
                nodes = n if n is not None else nodes
        self.last_result = SearchResult(move, score, depth, nodes, time.monotonic() - t0)
        return move

    def close(self) -> None:
        """Stop the engine: send quit, wait briefly, then terminate, then kill; always reap the process. Idempotent."""
        with self._close_lock:
            if self._closed:
                return
            self._closed = True
            proc = self.proc
            try:
                if proc.poll() is None and proc.stdin is not None:
                    with self._send_lock:
                        proc.stdin.write("quit\n")
                        proc.stdin.flush()
            except (BrokenPipeError, OSError, ValueError):
                pass
            for stop in (None, proc.terminate, proc.kill):
                if stop is not None and proc.poll() is None:
                    try:
                        stop()
                    except OSError:
                        pass
                try:
                    proc.wait(timeout=QUIT_SECONDS)
                    break
                except subprocess.TimeoutExpired:
                    continue
            if proc.poll() is None:   # not even kill worked within the wait: block until the OS reaps it
                proc.wait()
            try:
                if proc.stdin is not None:
                    with self._send_lock:
                        proc.stdin.close()
            except OSError:
                pass

    def __enter__(self) -> StockfishPlayer:
        """Use the player in a with block that closes it."""
        return self

    def __exit__(self, *exc: object) -> None:
        """Close the engine at the end of the with block."""
        self.close()
