# Chess 8x8 AI

A full 8x8 chess game in Python where you play against a computer opponent that picks moves with Minimax and alpha-beta pruning. Made for the AI course by a team of five.

The computer works only through the course game interface (initial state, actions, result, terminal test, utility). The team wrote every chess rule itself. python-chess is used only as a test oracle in `tests/`.

## Run it

Quick setup on Linux, macOS, or Windows (creates `.venv/`, installs `pygame` for `--gui`, and downloads Stockfish 19 into `.venv/` for AI vs Stockfish; add `--dev` for test tools, `--no-stockfish` to skip Stockfish, or `--run` to launch right away):

    ./setup                            Linux / macOS
    setup.bat                          Windows (CMD / PowerShell)
    python setup                       any OS

Or manually:

    python -m venv .venv
    source .venv/bin/activate          (Windows: .venv\Scripts\activate)
    pip install -r requirements.txt
    python main.py                     text version
    python main.py --ascii             plain letters instead of chess symbols
    python main.py --verbose           show depth, nodes and time of each AI move

The game itself needs no packages. For the pygame window install pygame once, then start it:

    pip install pygame
    python main.py --gui

Moves are typed as squares, for example `e2e4`, or `e7e8q` to promote to a queen. Other commands: `moves` (list the legal moves), `undo`, `resign`, `quit`.

In the window: click a piece then a square, or drag it (and premove while the AI thinks); `U` undo, `R` resign (press twice), `I` hint, `F` flip the board, `T` change the board theme, `P` switch piece style (Neo / Chessnut / Glyphs), `C` / `Shift+C` copy FEN / PGN, `M` mute, `H` controls, `F11` full screen, `←` `→` `Home` `End` or the move-list playback bar review the moves, `Esc` quit. The window ignores `--ascii`.

## Game modes and levels

Human vs Human, Human vs AI, AI vs AI, and (in the window only) AI vs Stockfish. The AI has three levels:

| Level | Search | Time per move |
| --- | --- | --- |
| Easy | depth 2, plays any move within 0.5 pawn of the best | 0.5 s |
| Medium | depth 3, move ordering | 1 s |
| Hard | iterative deepening up to depth 5 (usually 3 to 4 within the cap), move ordering, transposition table | 2 s |

Rating: about 1285 +/- 145 Elo (95%), from +7 =4 -9 in 20 games against Stockfish 19 at `UCI_Elo=1320`, 2 s per move ([report, section 5.6](docs/report.md#56-rating-against-stockfish)).

### AI vs Stockfish

The window's fourth mode plays our AI live against Stockfish. Stockfish is not part of this project (GPL-3.0); install it yourself, for example `apt install stockfish`, `brew install stockfish` or a build from stockfishchess.org. The game looks for it in `STOCKFISH_PATH` first, then `stockfish` on the PATH, then `/usr/games/stockfish`, `/opt/homebrew/bin/stockfish` and `/usr/local/bin/stockfish`:

    STOCKFISH_PATH=/path/to/stockfish python main.py --gui

Pick our AI's level, Stockfish's Elo (1320, Stockfish's lowest and the report's opponent, up to 2200; the value is clamped into the range the engine reports) and our AI's colour. Stockfish runs with `UCI_LimitStrength=true` and `Threads=1`, and gets the same time per move as our level (Easy 0.5 s, Medium 1 s, Hard 2 s). Pause, Delay and Step work as in AI vs AI. If Stockfish cannot be found or started, the window says so and goes back to the menu; the Stockfish process is stopped when the game ends, on New game and when the window closes.

## Run the tests

    pip install -r requirements-dev.txt
    pytest                             unit tests
    python scripts/fetch_test_data.py  downloads the tactics data once
    pytest -m perft
    pytest -m compare
    pytest -m tactics
    pytest -m speed

`pytest` runs everything that is not skipped; CI runs the unit job with `-m "not tactics and not speed"` because those two have their own jobs. `PERFT_DEEP=1 pytest -m perft` adds the slow perft depths. `SPEED_SLACK=1.5 pytest -m speed` is what CI uses.

## Project layout

The layers live in the `minimax_chess/` package. `ui` uses `ai` and `core`, `ai` uses `core`, and nothing imports upward.

| Layer | Folder | Job |
| --- | --- | --- |
| 1. Presentation | `minimax_chess/ui/` | text and pygame front ends |
| 2. Application | `minimax_chess/app/` | game loop, modes, history and undo |
| 3. Players | `minimax_chess/players/` | human, AI and Stockfish (external, UCI) players, one `get_move(game, state)` |
| 4. AI | `minimax_chess/ai/` | search, evaluation, difficulty presets |
| 5. Rules | `minimax_chess/core/` | board, legal moves, check, draws, FEN, hashing |

Also: `main.py` (entry point), `uci.py` (optional UCI adapter), `tools/match.py` and `tools/rating.py` (play two UCI engines against each other and estimate Elo), `scripts/fetch_test_data.py`, `docs/report.md` (the report with the design, diagrams and test results).

## Team

Mounir (team lead, @M9nx), Hisham, Yahia (@YAYA-69), Mostafa and Mohey.

### Module owners (who presents each module in the walkthrough)

| Member | Owns |
| --- | --- |
| Mounir (team lead, @M9nx) | `ai/search.py`, `ai/tt.py`, `ai/ordering.py`, `ai/levels.py`, `core/zobrist.py`, `players/stockfish_player.py` (and the AI vs Stockfish mode) |
| Hisham | `ai/evaluate.py`, `ai/pst.py` |
| Yahia (@YAYA-69) | `core/game.py`, `core/rules.py` |
| Mostafa | `core/types.py`, `core/board.py`, `core/fen.py`, `core/movegen.py` |
| Mohey | `app/session.py`, `players/` (human and AI players), CLI, GUI, `uci.py`, `tools/`, tests and perft |

All commits were made from the M9nx account.

## Credits

- Piece-square tables: PeSTO by Ronald Friederich, via the Chess Programming Wiki (CC BY-SA 3.0).
- Perft node counts from the Chess Programming Wiki perft results page (CC BY-SA 3.0).
- Project structure inspired by emilioarango/chess-engine (MIT): the structure only, no code was adapted (see `THIRD_PARTY_NOTICES.md`).
- Chessnut piece set by Alexis Luengas (Apache-2.0), unmodified SVGs in `minimax_chess/ui/pieces/chessnut/`.
- Testing setup inspired by ChessHarness (https://github.com/Fingolfin7/ChessHarness): the idea only, no code was taken from it.
- Win At Chess positions from jdart1/arasan-chess (`tests/wacnew.epd`, MIT terms, Jon Dart): downloaded by `scripts/fetch_test_data.py`, not committed.
- `quiet-labeled.epd` from KierenP/ChessTrainingSets (MIT): downloaded for optional tuning, not committed. See `tests/data/README.md` for sources.
- python-chess (GPL-3.0): used only in `tests/` as an accuracy reference, never in the game.
- Stockfish (GPL-3.0): a rating opponent for `tools/match.py` and the opponent in the optional AI vs Stockfish mode, run as a separate program over UCI on the user's machine; not included.
- Russell and Norvig, *Artificial Intelligence: A Modern Approach*, "Adversarial Search and Games": the Minimax and alpha-beta pseudocode the search follows.

## Licence

MIT. See `LICENSE` and `THIRD_PARTY_NOTICES.md`.
