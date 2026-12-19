# Written by: Mohey. A fake UCI engine for the Stockfish player tests, so CI never needs Stockfish installed.
# Run as a program it speaks just enough UCI; FAKE_UCI_* environment variables choose how it behaves and where it
# logs every line it receives. Imported, install() writes an executable launcher for it into a folder.
from __future__ import annotations

import os
import pathlib
import signal
import stat
import sys
import time

REPO = pathlib.Path(__file__).resolve().parent.parent
# FAKE_UCI_MODE: normal, crash_at_start, crash_on_go, silent_go, no_uciok, illegal or ignore_quit (also ignores SIGTERM)
# FAKE_UCI_ELO: "<min> <max>" of the declared UCI_Elo option, or "none"; FAKE_UCI_SCORE: "cp 34", "mate -2", ...
# FAKE_UCI_LOG: a file that receives every command line


def install(folder: pathlib.Path, name: str = "stockfish") -> str:
    """Write an executable launcher called name into folder that runs this fake engine; return its path."""
    launcher = folder / name
    launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{pathlib.Path(__file__).resolve()}" "$@"\n',
                        encoding="utf-8")
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return str(launcher)


def read_log(path: pathlib.Path) -> list[str]:
    """Return the lines the fake engine received, in order (empty if it wrote none)."""
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def main() -> int:
    """Answer UCI commands on stdin until quit or end of input."""
    sys.path.insert(0, str(REPO))
    from minimax_chess.core.game import ChessGame

    mode = os.environ.get("FAKE_UCI_MODE", "normal")
    log_path = os.environ.get("FAKE_UCI_LOG")
    elo = os.environ.get("FAKE_UCI_ELO", "1320 3190")
    score = os.environ.get("FAKE_UCI_SCORE", "cp 34")
    if mode == "crash_at_start":
        return 3
    if mode == "ignore_quit":
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    log = open(log_path, "a", encoding="utf-8") if log_path else None

    def out(text: str) -> None:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()

    game = ChessGame()
    state = game.initial_state()
    for line in sys.stdin:
        line = line.strip()
        if log is not None:
            log.write(line + "\n")
            log.flush()
        words = line.split()
        if not words:
            continue
        if words[0] == "uci":
            out("id name FakeFish 1")
            out("id author tests")
            out("option name Threads type spin default 1 min 1 max 512")
            out("option name UCI_LimitStrength type check default false")
            if elo != "none":
                low, high = elo.split()
                out(f"option name UCI_Elo type spin default {low} min {low} max {high}")
            if mode != "no_uciok":
                out("uciok")
        elif words[0] == "isready":
            out("readyok")
        elif words[0] == "position" and words[1:2] == ["fen"]:
            cut = words.index("moves") if "moves" in words else len(words)
            game = ChessGame(" ".join(words[2:cut]))
            state = game.initial_state()
        elif words[0] == "go":
            if mode == "crash_on_go":
                return 4
            if mode == "silent_go":
                continue
            out("info string thinking")
            out("info depth 1 seldepth 1 score cp 10 nodes 20 pv a2a3")
            out(f"info depth 7 seldepth 9 score {score} nodes 4321 nps 1000 pv e2e4")
            moves = sorted(game.move_to_uci(m) for m in game.actions(state))
            out("bestmove " + ("e2e5" if mode == "illegal" else moves[0] if moves else "(none)"))
        elif words[0] == "quit":
            if mode == "ignore_quit":
                while True:
                    time.sleep(1)
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
