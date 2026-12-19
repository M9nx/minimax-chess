# Written by: Mohey. Tests for tools/match.py: reading an engine's UCI_Elo range and clamping the requested value.
from __future__ import annotations

from tools.match import clamp_option, option_range

STOCKFISH = [
    "id name Stockfish 17",
    "option name Hash type spin default 16 min 1 max 33554432",
    "option name UCI_LimitStrength type check default false",
    "option name UCI_Elo type spin default 1320 min 1320 max 3190",
]


def test_option_range_is_read_from_the_option_line() -> None:
    assert option_range("UCI_Elo", STOCKFISH) == (1320, 3190)
    assert option_range("Hash", STOCKFISH) == (1, 33554432)


def test_option_range_is_none_when_missing_or_not_a_spin() -> None:
    assert option_range("UCI_Elo", ["option name Hash type spin default 16 min 1 max 99"]) is None
    assert option_range("UCI_LimitStrength", STOCKFISH) is None


def test_uci_elo_below_the_minimum_is_raised() -> None:
    assert clamp_option("UCI_Elo", "1000", STOCKFISH) == "1320"


def test_uci_elo_above_the_maximum_is_lowered() -> None:
    assert clamp_option("UCI_Elo", "4000", STOCKFISH) == "3190"


def test_uci_elo_inside_the_range_is_unchanged() -> None:
    assert clamp_option("UCI_Elo", "1500", STOCKFISH) == "1500"


def test_other_options_and_engines_without_a_range_are_unchanged() -> None:
    assert clamp_option("UCI_LimitStrength", "true", STOCKFISH) == "true"
    assert clamp_option("UCI_Elo", "1000", ["id name minimax-chess"]) == "1000"
    assert clamp_option("UCI_Elo", "abc", STOCKFISH) == "abc"
