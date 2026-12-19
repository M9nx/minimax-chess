# Written by: Mohey. Import guard: fails if any file outside tests/ imports python-chess.
import pathlib
import re

PATTERN = re.compile(r"^\s*(import\s+chess\b(?!_)|from\s+chess[\s.])", re.MULTILINE)

def test_game_code_never_imports_python_chess() -> None:
    repo = pathlib.Path(__file__).resolve().parent.parent
    files = list((repo / "minimax_chess").rglob("*.py"))
    files += [repo / "main.py", repo / "uci.py"]
    for folder in ("scripts", "tools"):
        files += list((repo / folder).rglob("*.py"))
    offenders = [str(p) for p in files if p.exists() and PATTERN.search(p.read_text(encoding="utf-8"))]
    assert offenders == [], f"python-chess imported in game code: {offenders}"
