# Chess 8x8

A full 8x8 chess game in Python 3.11 where the computer picks every move with classic Minimax plus alpha-beta pruning. It works only through the course game interface (initial state, actions, result, terminal test, utility). Three modes (Human vs AI, AI vs AI, Human vs Human), three levels (Easy, Medium, Hard), each answering in about 2 seconds. A pygame GUI is a bonus.

The team writes every chess rule itself. python-chess is used only as a test oracle in `tests/`.

## Run

```
pip install -r requirements-dev.txt
python main.py [--gui] [--ascii] [--verbose]
make test
```

## Project layout

Five layers, each calling only the layer below. They live inside the `minimax_chess/` package:

| Layer | Folder | Job |
| --- | --- | --- |
| 1. Presentation | `minimax_chess/ui/` | Draw the board, read input, show menus |
| 2. Application | `minimax_chess/app/` | Game loop, modes, history and undo |
| 3. Players | `minimax_chess/players/` | One `get_move(game, state)` for humans and AI |
| 4. AI | `minimax_chess/ai/` | Search, evaluate, difficulty presets |
| 5. Rules | `minimax_chess/core/` | Board, legal moves, check, draws, FEN, hashing |

## Team

Mounir (lead), Hisham, Yahia, Mostafa, Mohey.

## Licence

MIT, see `LICENSE` and `THIRD_PARTY_NOTICES.md`.
