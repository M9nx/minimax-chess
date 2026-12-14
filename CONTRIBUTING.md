# Contributing

1. Pick your task issue and branch from an up to date `main`: `git checkout -b <area>/<task>`.
2. Work only on files your task owns. Never change a stub signature without updating the design page first.
3. Small commits that start with the layer, for example `core: add castling to movegen`.
4. Before opening a PR run `ruff check .` and `pytest`.
5. Open a PR with the task name as the title and `Closes #N` in the body; fill the PR template.

## Rules

- Python 3.11, standard library only in `minimax_chess/` (pygame only in `ui/gui.py`).
- No `import chess` outside `tests/`.
- `minimax_chess/ai/` uses the rules only through `ChessGame` and `minimax_chess/core/types.py`.
- No `print` in `core/` or `ai/`.
- Type hints everywhere, a docstring on every public function, a header comment in every module.
- Square indexes, piece letters, castling bits and the start FEN come only from `core/types.py`.
- Never copy code from python-chess, ChessHarness, Sunfish or python-chess-minimax. Adapted MIT code needs a source comment and a `THIRD_PARTY_NOTICES.md` entry.
- Never commit test data; fetch it with `make data`.
- Never edit a test to make it pass.
