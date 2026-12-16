# Written by: Hisham. Downloads the test data (WAC, quiet-labeled.epd); never committed.
from __future__ import annotations

import argparse
import pathlib
import urllib.request
from typing import Final

WAC_URL: Final = "https://raw.githubusercontent.com/jdart1/arasan-chess/master/tests/wacnew.epd"
QUIET_URL: Final = "https://raw.githubusercontent.com/KierenP/ChessTrainingSets/master/quiet-labeled.epd"
DATA_DIR: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parent.parent / "tests" / "data"


def download(url: str, dest: pathlib.Path) -> None:
    """Download url to dest with urllib.request unless dest already exists. Return nothing."""
    if dest.exists():
        print(f"skip {dest.name}: already there")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=60) as response:
        tmp.write_bytes(response.read())
    tmp.replace(dest)  # only a complete file ever gets the final name
    print(f"saved {dest} ({dest.stat().st_size} bytes)")


def main(argv: list[str] | None = None) -> int:
    """Download WAC to tests/data/wac.epd. With --tuning also quiet-labeled.epd. Return 0 on success."""
    parser = argparse.ArgumentParser(description="Download the chess test data into tests/data.")
    parser.add_argument("--tuning", action="store_true", help="also download quiet-labeled.epd (Texel tuning)")
    args = parser.parse_args(argv)
    try:
        download(WAC_URL, DATA_DIR / "wac.epd")
        if args.tuning:
            download(QUIET_URL, DATA_DIR / "quiet-labeled.epd")
    except OSError as err:
        print(f"download failed: {err}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
