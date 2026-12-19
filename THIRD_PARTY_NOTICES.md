# Third-party notices

minimax-chess is licensed under the MIT License (see LICENSE).

## Current status

No third-party code has been adapted yet. Two third-party piece sets are included: the Neo PNG set and the Chessnut SVG set (see Active notices). The project follows the structure of emilioarango/chess-engine (MIT), and the blocks below are prepared so a notice can be activated as soon as code from either MIT project is adapted. When that happens, add a short comment naming the source next to the adapted code, move the matching block from "Prepared notices" into "Active notices", and list the files it covers.

## Active notices

### Neo PNG piece set (from adityaanilraut/Chess-engine)
Source: https://github.com/adityaanilraut/Chess-engine/tree/main/Images
Used in: minimax_chess/ui/pieces/neo/ (wp.png ... bk.png), loaded as the default piece set by minimax_chess/ui/gui.py
What was used: the twelve 150x150 RGBA chess piece PNG files, scaled in memory when loaded by the GUI.
Notes: repository README declares the MIT License and credits the piece graphics to chess.com.

### Chessnut piece set (Apache License 2.0)
Source: https://github.com/LexLuengas/chessnut-pieces
Copyright 2015 Alexis Luengas
Used in: minimax_chess/ui/pieces/chessnut/ (wK.svg ... bP.svg), loaded by minimax_chess/ui/gui.py
What was used: the twelve piece SVG files, unmodified (the GUI resizes them in memory when it loads them).
Licence: Apache License 2.0, full text in minimax_chess/ui/pieces/chessnut/LICENSE.txt (also
http://www.apache.org/licenses/LICENSE-2.0). The set was chosen because its licence is compatible with this
project's MIT licence; it is also one of the piece sets lichess.org ships.

## Entry template

```
### <project name> (<licence>)
Source: <repository URL>
Used in: <files or modules in this repo>
What was adapted: <short description>
<full licence text, including the original copyright line>
```

## Prepared notices (activate only if code is adapted)

### emilioarango/chess-engine (MIT)
Source: https://github.com/emilioarango/chess-engine
Licence file: https://github.com/emilioarango/chess-engine/blob/main/LICENSE
Used in: to be filled in if code or structure is adapted.
Status: prepared, not active.

```
MIT License

Copyright (c) 2026 Emilio Arango

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

### GeorgesCoding/Chess (MIT)
Source: https://github.com/GeorgesCoding/Chess
Licence file: https://github.com/GeorgesCoding/Chess/blob/main/LICENSE.txt
Used in: to be filled in, only if anything is taken for the pygame GUI.
Status: prepared, not active.

```
MIT License

Copyright (c) 2024 George Chen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Inspiration only (no code taken)

- ChessHarness (https://github.com/Fingolfin7/ChessHarness) has no licence. It is credited in the README as an inspiration only, and it may be run locally as a rating arena. No code from it is copied or included.
- Sunfish (GPL-3.0) and python-chess-minimax (GPL-2.0) may be read for ideas only. No code from them is included.

## Development-only dependency

- python-chess (GPL-3.0) is installed only through requirements-dev.txt and imported only by tests, as an accuracy reference. It is not part of the game and is not distributed with it.

## Data and references

- Test data: WAC (from jdart1/arasan-chess, tests/wacnew.epd) and quiet-labeled.epd (from KierenP/ChessTrainingSets, origin Zurichess) are downloaded by scripts/fetch_test_data.py into tests/data/ and are not committed or redistributed. Lichess puzzles are CC0 and are also downloaded rather than committed.
- PeSTO piece-square tables by Ronald Friederich, via the Chess Programming Wiki (content licensed CC BY-SA 3.0): https://www.chessprogramming.org/PeSTO%27s_Evaluation_Function (used in minimax_chess/ai/pst.py).
- Simplified Evaluation Function tables and perft node counts come from the Chess Programming Wiki and are credited in the README. The sources of every file in tests/data/ are listed in tests/data/README.md.
