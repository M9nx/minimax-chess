# Written by: Mohey. Tests for the pygame GUI helpers: menu pages, pacing, titles. Skipped when pygame is not installed.
from __future__ import annotations

import os
import threading
import time

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")   # no window, no sound card needed
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pygame = pytest.importorskip("pygame")

from minimax_chess.ai.levels import EASY, HARD, MEDIUM  # noqa: E402
from minimax_chess.app.session import Mode  # noqa: E402
from minimax_chess.core.types import BLACK, WHITE  # noqa: E402
from minimax_chess.players.ai_player import AIPlayer  # noqa: E402
from minimax_chess.ui import gui  # noqa: E402


@pytest.fixture(scope="module")
def fonts() -> gui._Fonts:
    pygame.font.init()
    return gui._load_fonts()


def scripted_menu(monkeypatch: pytest.MonkeyPatch, answers: list[int]) -> list[str]:
    """Replace the menu page with scripted clicks; return the list that collects the page titles."""
    titles: list[str] = []
    it = iter(answers)

    def fake_choose(screen, clock, fonts, title, options, back):  # type: ignore[no-untyped-def]
        titles.append(title)
        return next(it)

    monkeypatch.setattr(gui, "_choose", fake_choose)
    return titles


def test_ai_vs_ai_asks_for_each_side_level(monkeypatch: pytest.MonkeyPatch) -> None:
    titles = scripted_menu(monkeypatch, [1, 2, 0])   # AI vs AI, White Hard, Black Easy
    assert gui._menu(None, None, None) == (Mode.AI_VS_AI, HARD, EASY, WHITE)  # type: ignore[arg-type]
    assert titles == ["Choose a mode", "White's level", "Black's level"]


def test_human_vs_ai_asks_one_level_and_the_colour(monkeypatch: pytest.MonkeyPatch) -> None:
    titles = scripted_menu(monkeypatch, [0, 1, 1])   # Human vs AI, Medium, play Black
    assert gui._menu(None, None, None) == (Mode.HUMAN_VS_AI, MEDIUM, MEDIUM, BLACK)  # type: ignore[arg-type]
    assert titles == ["Choose a mode", "Choose a level", "Play as"]


def test_human_vs_human_asks_nothing_more(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted_menu(monkeypatch, [2])
    assert gui._menu(None, None, None)[0] is Mode.HUMAN_VS_HUMAN  # type: ignore[arg-type,index]


def test_back_from_black_level_returns_to_white_level(monkeypatch: pytest.MonkeyPatch) -> None:
    titles = scripted_menu(monkeypatch, [1, 0, gui.BACK, 2, 1])   # Black page, Back, White Hard, Black Medium
    assert gui._menu(None, None, None) == (Mode.AI_VS_AI, HARD, MEDIUM, WHITE)  # type: ignore[arg-type]
    assert titles == ["Choose a mode", "White's level", "Black's level", "White's level", "Black's level"]


def test_level_cards_are_honest() -> None:
    assert gui.LEVEL_CARDS == [("Easy", "Depth up to 2"), ("Medium", "Depth up to 3, up to 1 s"),
                               ("Hard", "Depth up to 5, up to 2 s")]


def test_title_names_both_sides_and_fits_the_panel(fonts: gui._Fonts) -> None:
    white, black = AIPlayer(HARD, "w"), AIPlayer(EASY, "b")
    title = gui._game_title(white, black, Mode.AI_VS_AI)
    assert title == "White: AI Hard  vs  Black: AI Easy"
    lines, font = gui._title_lines(fonts, title)
    assert len(lines) == 2 and all(font.size(line)[0] <= gui.PANEL_W for line in lines)
    assert gui._player_names(white, black, Mode.AI_VS_AI) == ("AI · Hard", "AI · Easy")


def test_short_titles_stay_on_one_line(fonts: gui._Fonts) -> None:
    ai = AIPlayer(MEDIUM, "ai")
    assert gui._game_title(ai, ai, Mode.HUMAN_VS_AI) == "Human vs AI · Medium"
    assert gui._title_lines(fonts, "Human vs AI · Medium")[0] == ["Human vs AI · Medium"]


def test_delay_cycles_through_the_three_options() -> None:
    pace = gui._Pace(delay=0.5)
    seen = []
    for _ in range(4):
        pace.cycle_delay()
        seen.append(pace.delay)
    assert seen == [1.0, 0.0, 0.5, 1.0]


def test_wait_returns_at_once_without_delay_or_pause() -> None:
    pace = gui._Pace(delay=0.0)
    t0 = time.monotonic()
    pace.wait(threading.Event())
    assert time.monotonic() - t0 < 0.2 and not pace.blocked


def test_wait_holds_while_paused_and_continues_on_resume() -> None:
    pace = gui._Pace(delay=0.0)
    pace.toggle_pause()
    done = threading.Event()
    threading.Thread(target=lambda: (pace.wait(threading.Event()), done.set()), daemon=True).start()
    assert not done.wait(0.3) and pace.blocked    # still held after 0.3 s
    pace.toggle_pause()
    assert done.wait(1.0) and not pace.blocked


def test_wait_ends_when_the_game_is_abandoned() -> None:
    pace = gui._Pace(delay=0.0)
    pace.toggle_pause()
    stop = threading.Event()
    done = threading.Event()
    threading.Thread(target=lambda: (pace.wait(stop), done.set()), daemon=True).start()
    stop.set()
    assert done.wait(1.0)


def test_captured_icons_are_smaller_than_the_small_set(fonts: gui._Fonts) -> None:
    _, small = gui._piece_sets(fonts)
    tiny = gui._tiny_set(small)
    assert tiny.keys() == small.keys()
    assert all(tiny[p].get_width() < small[p].get_width() for p in small)
