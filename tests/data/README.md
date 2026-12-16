# Test data

Only small files are committed here. Large test data (WAC, quiet-labeled.epd, Lichess puzzles) is downloaded by `scripts/fetch_test_data.py` and is never committed.

## perft.txt

Six perft positions with their node counts for depths 1 to 3, one per line as `name ; fen ; counts`.
Source: Chess Programming Wiki, "Perft Results" (https://www.chessprogramming.org/Perft_Results).
Every count was re-checked with python-chess (`board.legal_moves`, `push`, `pop`) to depth 3.
Deeper counts used only by the local `PERFT_DEEP=1` run (start depth 4 = 197,281; position3 depth 4 = 43,238 and depth 5 = 674,624) live in `tests/test_perft.py`.

## Downloaded files (never committed)

`python scripts/fetch_test_data.py` saves these into this folder; `.gitignore` keeps them out of git.

- `wac.epd`: the Win At Chess suite (300 positions) from jdart1/arasan-chess, `tests/wacnew.epd`, Arasan licence (MIT-style, covers its tests folder).
  https://raw.githubusercontent.com/jdart1/arasan-chess/master/tests/wacnew.epd
- `quiet-labeled.epd` (only with `--tuning`): from KierenP/ChessTrainingSets (MIT repo; the data comes from Zurichess, licence not separately stated). Used only for optional Texel tuning.
  https://raw.githubusercontent.com/KierenP/ChessTrainingSets/master/quiet-labeled.epd
