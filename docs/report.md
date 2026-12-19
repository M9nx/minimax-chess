# Chess 8x8 AI: report

Team: Mounir (lead), Hisham, Yahia, Mostafa, Mohey. Course: Artificial Intelligence. Repository: https://github.com/M9nx/minimax-chess

## 1. The problem as a game

The computer plays chess through the course game interface, implemented by `ChessGame` (`minimax_chess/core/game.py`). The search (`minimax_chess/ai/`) sees nothing else.

| Part | In the code | Meaning |
| --- | --- | --- |
| Initial state | `initial_state()` | The position given to `ChessGame(fen)`, by default the standard start position. |
| Player | `player(s)` | The side to move. |
| Actions | `actions(s)` | Every legal move in `s` (a fresh list). Legality is decided once per state and cached. |
| Result | `result(s, a)` | The state after move `a`. It never changes `s` and raises `IllegalMoveError` for an illegal move. |
| Terminal test | `terminal_test(s)` | True on checkmate, stalemate, fifty-move rule, threefold repetition or insufficient material. |
| Utility | `utility(s, p)` | +1 if `p` won, -1 if `p` lost, 0 for a draw. Only defined on terminal states. |

A `State` is an immutable record: the 64 squares, side to move, castling rights, en passant square, halfmove clock, move number, king squares, a 64-bit Zobrist hash and the hashes of earlier positions since the last capture or pawn move (for threefold repetition). Chess is a two-player, zero-sum game with perfect information, so Minimax applies.

## 2. Architecture

Five layers. `ui` uses `ai` and `core`, `ai` uses `core`, and nothing imports upward.

```mermaid
flowchart TD
    UI["ui/ : cli.py, gui.py (draw, read input)"]
    APP["app/ : GameSession (loop, modes, undo)"]
    PL["players/ : HumanPlayer, AIPlayer, StockfishPlayer (get_move)"]
    AI["ai/ : search, evaluate, ordering, tt, levels"]
    CORE["core/ : types, board, fen, movegen, rules, zobrist, ChessGame"]
    UI --> APP --> PL --> AI --> CORE
```

Rules the layers keep: `ai/` talks to the rules only through `ChessGame` and the types in `core/types.py`; `core/` and `ai/` never print; `ui/` contains no chess rules (the GUI only highlights what `ChessGame.actions` returns); python-chess appears only in `tests/` and `requirements-dev.txt`. A unit test scans the code for a stray `import chess`.

```mermaid
classDiagram
    class ChessGame {
        +initial_state() State
        +player(s) Color
        +actions(s) list~Move~
        +result(s, a) State
        +terminal_test(s) bool
        +utility(s, p) int
        +uci_to_move(s, text) Move
        +outcome(s) Outcome
    }
    class Searcher {
        +max_value(state, alpha, beta, depth) int
        +min_value(state, alpha, beta, depth) int
        +search(state) SearchResult
    }
    class Level { name; max_depth; time_cap; use_ordering; use_tt; random_margin }
    class TranspositionTable { get(key); store(...) }
    class Player { <<interface>> +get_move(game, state) }
    class HumanPlayer
    class AIPlayer
    class StockfishPlayer
    class GameSession { +run() Outcome }
    class View { <<protocol>> }
    Player <|-- HumanPlayer
    Player <|-- AIPlayer
    Player <|-- StockfishPlayer
    AIPlayer --> Searcher : alphabeta_search
    Searcher --> ChessGame
    Searcher --> Level
    Searcher --> TranspositionTable
    GameSession --> Player
    GameSession --> View
    GameSession --> ChessGame
```

`GameSession` runs one game for any pair of players and talks to the screen only through a `View`. `CliView` prints to the terminal. `GuiView` hands events to the pygame loop, which runs in the main thread while the session runs in a worker thread, so the window stays responsive while the AI thinks.

The window has a fourth mode, **AI vs Stockfish**. `StockfishPlayer` talks to an external Stockfish binary over UCI via `subprocess`, with `UCI_LimitStrength=true`, `UCI_Elo` clamped with a 1320 floor, and clean process shutdown. `tools/match.py` uses the same UCI handshake for rating matches against Stockfish.

## 3. Search

`Searcher` (`minimax_chess/ai/search.py`) implements the classic pair `max_value` and `min_value` with alpha-beta pruning: the terminal test comes first, then the depth test (static evaluation), then the loop over `actions`, with a single cutoff test per node (`v >= beta` in `max_value`, `v <= alpha` in `min_value`). Terminal scores are `MATE - ply`, so a faster mate scores higher.

Speed-ups, each switched on by the level:

- **Move ordering** (`ai/ordering.py`): the transposition-table move first, then captures by MVV-LVA (most valuable victim, least valuable attacker), quiet promotions, killer moves, then the rest. Good ordering makes alpha-beta cut earlier.
- **Iterative deepening:** search depth 1, 2, 3, ... and keep the result of the last finished depth. The best move of the previous depth is searched first at the next one.
- **Time cap:** a `Deadline` is checked every 64 nodes from depth 2 on and raises `TimeUp`; the unfinished depth is dropped. Depth 1 always finishes, so a move always exists.
- **Transposition table** (`ai/tt.py`): keyed by the Zobrist hash, stores depth, value, bound type (exact, lower, upper) and best move. Mate scores are stored relative to the node so they stay correct at another ply. Hard only.

Levels (`ai/levels.py`):

| Level | Max depth | Time cap | Ordering | TT | Random margin |
| --- | --- | --- | --- | --- | --- |
| Easy | 2 | 0.5 s | no | no | 50 cp: plays any move within 50 centipawns of the best |
| Medium | 3 | 1.0 s | yes | no | 0 |
| Hard | 5 | 2.0 s | yes | yes | 0 |

Known limit: there is no quiescence search, so the horizon effect applies at the leaves.

## 4. Evaluation

`evaluate(state, player)` (`ai/evaluate.py`) returns centipawns from `player`'s point of view: material plus piece-square tables with a tapered middlegame/endgame blend (PeSTO values and tables; the phase goes from 24 with all pieces to 0 with only kings and pawns). The per-square scores are precomputed once, signed from White's side, so one pass over the board gives both phases. A mirrored position scores exactly the negative (the division rounds toward zero).

## 5. Testing

Every number below was measured on the development machine on 2026-12-16 (Python 3.11).

### 5.1 Test suites

| Suite | Command | Result |
| --- | --- | --- |
| Lint | `ruff check .` | passes |
| Unit tests (CI unit job) | `pytest -m "not tactics and not speed"` | 257 passed, 6 skipped (the deep perft cases, GUI without pygame, tactics data not fetched, Stockfish not installed), 82 s |
| Perft | `pytest -m perft` | 19 passed, 3 skipped, 5 s |
| Perft, deep | `PERFT_DEEP=1 pytest -m perft` | 22 passed, 23 s |
| python-chess comparison | `pytest -m compare` | 10 passed, 29 s (200 seeded random games, move lists and states compared after every ply) |
| Tactics | `pytest -m tactics` | passed, 46 s, 18 of 30 solved (floor 15) |
| Speed | `pytest -m speed` and `SPEED_SLACK=1.5 pytest -m speed` | 15 passed each, 12 s |

An import-guard test fails the build if any file outside `tests/` imports python-chess.

### 5.2 Perft

The counts come from the Chess Programming Wiki perft results page (`tests/data/perft.txt`) and match at every depth tested. Deeper counts: start position depth 4 is 197,281; position 3 depth 4 is 43,238 and depth 5 is 674,624.

| Position | Depth 1 | Depth 2 | Depth 3 |
| --- | --- | --- | --- |
| Start | 20 | 400 | 8,902 |
| Kiwipete | 48 | 2,039 | 97,862 |
| Position 3 | 14 | 191 | 2,812 |
| Position 4 | 6 | 264 | 9,467 |
| Position 5 | 44 | 1,486 | 62,379 |
| Position 6 | 46 | 2,079 | 89,890 |

### 5.3 Tactics (first 30 Win At Chess positions, Hard, 2 s per move, fresh table each)

Solved 18 of 30: WAC.001, 003, 004, 005, 006, 008, 009, 010, 011, 012, 016, 020, 022, 024, 025, 026, 027, 028. Missed: 002, 007, 013, 014, 015, 017, 018, 019, 021, 023, 029, 030. The gate is `MIN_SOLVED = 15`.

### 5.4 Speed

Answer time per level on the five perft positions (start, Kiwipete, positions 4, 5, 6), measured by `tests/test_speed.py` after the search time-margin fix (the search stops 0.1 s before the cap and does not start a depth it cannot finish):

| Level | Answer times | Depth reached | Cap |
| --- | --- | --- | --- |
| Easy | 0.05 to 0.43 s | 2 | 0.5 s |
| Medium | 0.06 to 0.47 s | 3 | 1.0 s |
| Hard | 1.43 to 1.91 s | 4 | 2.0 s |

Hard per position: start 1.90 s, Kiwipete 1.43 s, position 4 1.91 s, position 5 1.90 s, position 6 1.90 s. Before the fix Hard took 2.00 to 2.01 s on all five (2.14 s once, on WAC.028).

### 5.5 Mode and level matrix

Each cell was run through the real CLI (`run_cli` with `--verbose` output, scripted input), stopping after up to 12 AI moves. Times are the "s" figures `--verbose` prints, to 0.1 s. This was done on the development machine, not on the demo laptop.

| Mode | Level | AI moves | Slowest | Average |
| --- | --- | --- | --- | --- |
| Human vs AI | Easy | 5 | 0.2 s | 0.12 s |
| Human vs AI | Medium | 7 | 0.2 s | 0.13 s |
| Human vs AI | Hard | 12 | 2.1 s | 1.77 s |
| AI vs AI | Easy | 12 | 0.1 s | 0.09 s |
| AI vs AI | Medium | 12 | 0.7 s | 0.24 s |
| AI vs AI | Hard | 12 | 1.9 s | 1.88 s |
| Human vs Human | no AI | n/a | n/a | n/a |

Hard answers in 1.9 s on most moves. In this table's run one Human vs AI move showed 2.1 s; three repeat runs of that cell peaked at 1.9, 2.0 and 2.0 s, so an occasional move can land about 0.1 s over the 2.0 s cap. Human vs Human has no AI; it is covered by `tests/test_session.py`. The Human vs AI rows with fewer than 12 moves ended early because the scripted human ran out of legal moves. The `--ascii` flag and the GUI were not part of this matrix.

### 5.6 Rating against Stockfish

Setup: Stockfish 19 (official Linux x86-64 build, "id name Stockfish 19") with `Threads=1`, `UCI_LimitStrength=true` and `UCI_Elo=1320` (Stockfish's lowest setting), against our engine through `uci.py` (the Hard preset), 2 s per move for both (`--movetime 2000`), 20 games with alternating colours (10 with White, 10 with Black), played with `tools/match.py`. Machine: Intel Core i7-14650HX (8 performance and 8 efficiency cores, 24 threads), Linux, Python 3.11. To save time the 20 games ran as five series of 4 games at the same time, each series pinned to its own performance core (`taskset`), so only one engine thought on a core at any moment. One game reached `tools/match.py`'s 300-ply limit and was scored as a draw.

Result: +7 =4 -9 (7 wins, 4 draws, 9 losses), score 9/20 = 45%. `tools/rating.py --pgn ... --name Minimax --opponent-elo 1320` printed:

    +7 =4 -9 over 20 games, score 0.450
    estimated rating 1285 +/- 145 (95%), against an opponent rated 1320

The interval is roughly 1135 to 1425 and contains 1320, so the engine is statistically level with Stockfish at that setting. UCI_Elo is calibrated to CCRL 40/4 at 60s+0.6s (Stockfish PR #2225), so this is an engine-scale estimate, not a FIDE rating.

## 6. Team roles

Module owners (who presents each module in the walkthrough):

| Member | Owns |
| --- | --- |
| Mounir (lead, @M9nx) | `ai/search.py`, `ai/tt.py`, `ai/ordering.py`, `ai/levels.py`, `core/zobrist.py`, `players/stockfish_player.py` (and the AI vs Stockfish mode) |
| Hisham | `ai/evaluate.py`, `ai/pst.py` |
| Yahia (@YAYA-69) | `core/game.py`, `core/rules.py` |
| Mostafa | `core/types.py`, `core/board.py`, `core/fen.py`, `core/movegen.py` |
| Mohey | `app/session.py`, `players/` (human and AI players), CLI, GUI, `uci.py`, `tools/`, tests and perft |

All commits were made from the M9nx account.

## 7. Known limits

- Hard searches up to depth 5, usually 3 to 4 within the 2 s cap. Easy sometimes returns its depth 1 move on heavy positions (its depth 2 needs about 0.4 to 0.5 s from a cold start), which is fine for the weakest level.
- No quiescence search and no check extension, so tactics deeper than the horizon are missed; Hard solves 18 of the first 30 WAC positions, and misses for example WAC.002 and WAC.018 even when it finishes depth 5 quickly.
- The evaluation has no mobility, king safety or pawn structure terms.
- The GUI was checked headlessly (scripted events, screenshots) and the manual 3x3 matrix below was run through the CLI with scripted input, not by hand on the demo laptop. Window scaling needs a real display.
- The rating estimate against Stockfish (section 5.6) is 1285 +/- 145 (95%) from only 20 games against `UCI_Elo=1320`. The interval is roughly 1135 to 1425 and contains 1320, so the engine is statistically level with Stockfish at that setting. UCI_Elo is calibrated to CCRL 40/4 at 60s+0.6s (Stockfish PR #2225), so this is an engine-scale estimate, not a FIDE rating.
- Lichess puzzles and Texel tuning were left out.

## 8. References

- Russell and Norvig, *Artificial Intelligence: A Modern Approach*, "Adversarial Search and Games": Minimax and alpha-beta pruning.
- Chess Programming Wiki (CC BY-SA 3.0): PeSTO's Evaluation Function (tables by Ronald Friederich, used in `ai/pst.py`) and the Perft Results page (every perft count in `tests/data/perft.txt`).
- Win At Chess (WAC) positions from jdart1/arasan-chess, `tests/wacnew.epd` (MIT terms, Jon Dart): downloaded by `scripts/fetch_test_data.py`, never committed.
- `quiet-labeled.epd` from KierenP/ChessTrainingSets (MIT): downloaded for optional tuning, never committed.
- emilioarango/chess-engine (MIT): the project structure was inspired by it; no code was adapted (see `THIRD_PARTY_NOTICES.md`).
- ChessHarness (https://github.com/Fingolfin7/ChessHarness): the idea of a local rating arena only; no code taken.
- python-chess (GPL-3.0): test oracle in `tests/` only, never part of the game.
- Chessnut piece set by Alexis Luengas (Apache-2.0), unmodified SVGs in `minimax_chess/ui/pieces/chessnut/`.
- Stockfish (GPL-3.0): a rating opponent for `tools/match.py` and the opponent in the optional AI vs Stockfish GUI mode, run as a separate program over UCI on the user's machine; not included.
