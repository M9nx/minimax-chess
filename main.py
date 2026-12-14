# Written by: Mohey. Entry point: python main.py [--gui] [--ascii] [--verbose]
from __future__ import annotations

import argparse


def main(argv: list[str] | None = None) -> int:
    """Parse --gui, --ascii and --verbose, start the CLI or the GUI and return the exit code."""
    parser = argparse.ArgumentParser(prog="main.py", description="Chess 8x8 with a Minimax computer player.")
    parser.add_argument("--gui", action="store_true", help="use the pygame window instead of the terminal")
    parser.add_argument("--ascii", action="store_true", help="draw pieces as letters instead of unicode symbols")
    parser.add_argument("--verbose", action="store_true", help="show the depth, nodes and time of each AI move")
    args = parser.parse_args(argv)
    if args.gui:
        from minimax_chess.ui.gui import main as run_gui  # pygame is only needed here

        return run_gui(["--ascii"] * args.ascii + ["--verbose"] * args.verbose)
    from minimax_chess.ui.cli import run_cli

    run_cli(ascii_only=args.ascii, verbose=args.verbose)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
