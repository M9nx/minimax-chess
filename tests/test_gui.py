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


@pytest.fixture
def fonts() -> gui._Fonts:
    pygame.font.init()   # per test: run_gui's pygame.quit() in another test closes the font library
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
    assert gui.LEVEL_CARDS == [("Easy", "Depth up to 2, up to 0.5 s, sometimes a slightly weaker move"),
                               ("Medium", "Depth up to 3, up to 1 s"),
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


# ---- evaluation bar ----------------------------------------------------------------------------------------------
def test_eval_label_shows_pawns_and_mates() -> None:
    assert gui.eval_label(0) == "0.0"
    assert gui.eval_label(130) == "+1.3"
    assert gui.eval_label(-40) == "-0.4"
    assert gui.eval_label(gui.MATE - 5) == "M3"      # mate on the AI's third move
    assert gui.eval_label(-(gui.MATE - 2)) == "-M1"


def test_eval_share_is_level_at_zero_and_leans_to_the_side_ahead() -> None:
    assert gui.eval_share(None) == 0.5
    assert gui.eval_share(0) == 0.5
    assert 0.5 < gui.eval_share(150) < gui.eval_share(600) <= 0.95
    assert gui.eval_share(-150) == pytest.approx(1 - gui.eval_share(150))
    assert gui.eval_share(gui.MATE - 3) == 1.0 and gui.eval_share(-(gui.MATE - 3)) == 0.0


def new_board() -> gui._Board:
    from minimax_chess.core.game import ChessGame
    game = ChessGame()
    state = game.initial_state()
    board = gui._Board(game, False, False, ("White", "Black"), None, 1.0, state)
    board.apply(("state", state, None))
    return board


def play(board: gui._Board, uci: str, score: int | None) -> None:
    """Feed the board a search result (from the mover's view) and then the move, as the session does."""
    from minimax_chess.ai.search import SearchResult
    move = next(m for m in board.legal if board.game.move_to_uci(m) == uci)
    if score is not None:
        board.apply(("search", "AI", SearchResult(move, score, 3, 100, 0.1)))
    board.apply(("state", board.game.result(board.state, move), move))


def test_scores_are_stored_from_whites_view_and_follow_review() -> None:
    board = new_board()
    play(board, "e2e4", 40)      # White's search: +0.4 for White
    play(board, "e7e5", 25)      # Black's search: +0.25 for Black, so -0.25 for White
    play(board, "g1f3", None)    # a human move: no new score
    assert board.evals == [None, 40, -25, None]
    assert board.shown_eval() == -25     # the newest known score
    board.set_view(1)
    assert board.shown_eval() == 40
    board.set_view(0)
    assert board.shown_eval() is None


def test_undo_drops_the_scores_of_the_undone_positions() -> None:
    board = new_board()
    start = board.state
    play(board, "e2e4", 40)
    play(board, "e7e5", 25)
    board.apply(("state", start, None))   # the session went back to the start
    assert board.evals == [None]


# ---- right-click marks and arrows ------------------------------------------------------------------------------
def test_right_click_toggles_a_mark_and_right_drag_toggles_an_arrow() -> None:
    board = new_board()
    board.annotate(12, 12)
    assert board.marks == {12}
    board.annotate(12, 12)
    assert board.marks == set()
    board.annotate(6, 21)                  # g1 to f3
    board.annotate(12, 28, "green")        # e2 to e4
    assert board.arrows == {(6, 21): "orange", (12, 28): "green"}
    board.annotate(6, 21)                  # the same arrow again removes it
    board.annotate(12, 28, "blue")         # another colour replaces it
    assert board.arrows == {(12, 28): "blue"}
    board.annotate(None, 28)               # a press that started off the board does nothing
    assert board.arrows == {(12, 28): "blue"}


def test_a_new_position_clears_the_annotations() -> None:
    board = new_board()
    board.annotate(12, 12)
    board.annotate(12, 28)
    play(board, "e2e4", None)
    assert board.marks == set() and board.arrows == {}


def test_arrow_shape_has_a_head_only_when_asked() -> None:
    assert len(gui._arrow_shape((0, 0), (0, 200), head=True)) == 7
    assert len(gui._arrow_shape((0, 0), (0, 200), head=False)) == 4


# ---- keyboard on the menu --------------------------------------------------------------------------------------
def test_menu_keys_move_the_focus_and_pick() -> None:
    assert gui._menu_key(pygame.K_DOWN, 0, 3, back=False) == (1,)
    assert gui._menu_key(pygame.K_DOWN, 2, 3, back=False) == (0,)     # wraps around
    assert gui._menu_key(pygame.K_UP, 0, 3, back=False) == (2,)
    assert gui._menu_key(pygame.K_RETURN, 2, 3, back=False) == 2
    assert gui._menu_key(pygame.K_2, 0, 3, back=False) == 1
    assert gui._menu_key(pygame.K_3, 0, 2, back=False) is None       # only two cards on this page
    assert gui._menu_key(pygame.K_BACKSPACE, 0, 3, back=True) == gui.BACK
    assert gui._menu_key(pygame.K_BACKSPACE, 0, 3, back=False) is None


# ---- rematch -----------------------------------------------------------------------------------------------------
def test_rematch_switches_the_sides() -> None:
    assert gui.rematch_choice((Mode.AI_VS_AI, HARD, EASY, WHITE)) == (Mode.AI_VS_AI, EASY, HARD, BLACK)
    assert gui.rematch_choice((Mode.HUMAN_VS_AI, MEDIUM, MEDIUM, WHITE)) == (Mode.HUMAN_VS_AI, MEDIUM, MEDIUM, BLACK)
    assert gui.rematch_choice((Mode.HUMAN_VS_AI, MEDIUM, MEDIUM, BLACK))[3] is WHITE


def test_rematch_buttons_fit_inside_the_game_over_card() -> None:
    for rect in (gui.MODAL_REMATCH, gui.MODAL_NEW, gui.MODAL_CLOSE):
        assert gui.MODAL.contains(rect)
    assert not gui.MODAL_NEW.colliderect(gui.MODAL_CLOSE)
    assert not gui.MODAL_REMATCH.colliderect(gui.MODAL_NEW)


def test_run_gui_starts_a_rematch_without_the_menu(monkeypatch: pytest.MonkeyPatch) -> None:
    menus = iter([(Mode.AI_VS_AI, HARD, EASY, WHITE), None])
    games: list[tuple[object, ...]] = []

    def fake_menu(screen, clock, fonts):  # type: ignore[no-untyped-def]
        return next(menus)

    def fake_play(screen, clock, game, mode, level, color, verbose, fonts, sounds, prefs, black_level):  # type: ignore[no-untyped-def]
        games.append((mode, level, black_level, color))
        prefs.rematch = len(games) == 1      # the first game ends with Rematch, the second with New game
        return True

    monkeypatch.setattr(gui, "_menu", fake_menu)
    monkeypatch.setattr(gui, "_play_game", fake_play)
    gui.run_gui()
    assert games == [(Mode.AI_VS_AI, HARD, EASY, WHITE), (Mode.AI_VS_AI, EASY, HARD, BLACK)]


# ---- step and hint -----------------------------------------------------------------------------------------------
def test_step_lets_one_move_through_while_paused() -> None:
    pace = gui._Pace(delay=0.0)
    pace.step()                      # not paused: a step means nothing
    assert not pace.step_once
    pace.toggle_pause()
    pace.step()
    stop = threading.Event()
    t0 = time.monotonic()
    pace.wait(stop)                  # returns at once thanks to the step
    assert time.monotonic() - t0 < 0.5 and pace.paused and not pace.step_once
    done = threading.Event()
    threading.Thread(target=lambda: (pace.wait(stop), done.set()), daemon=True).start()
    assert not done.wait(0.3)        # the next wait holds again
    stop.set()
    assert done.wait(1.0)


def test_a_hint_draws_a_green_arrow_and_names_the_move() -> None:
    from minimax_chess.ai.search import SearchResult
    board = new_board()
    move = next(m for m in board.legal if board.game.move_to_uci(m) == "g1f3")
    board.hint_busy = True
    board.apply(("hint", board.state, SearchResult(move, 20, 3, 500, 0.2)))
    assert not board.hint_busy
    assert board.arrows == {(move.from_sq, move.to_sq): "green"}
    assert board.message.startswith("Hint: Nf3")


def test_a_stale_hint_is_ignored() -> None:
    from minimax_chess.ai.search import SearchResult
    board = new_board()
    old = board.state
    move = next(m for m in board.legal if board.game.move_to_uci(m) == "g1f3")
    play(board, "e2e4", None)        # the position changed while the hint was searching
    board.apply(("hint", old, SearchResult(move, 20, 3, 500, 0.2)))
    assert board.arrows == {} and board.message == ""


def test_the_panel_buttons_do_not_overlap() -> None:
    rects = [gui.BTN_UNDO, gui.BTN_RESIGN, gui.BTN_HINT, gui.BTN_FLIP, gui.BTN_NEW, gui.BTN_SOUND, gui.BTN_THEME]
    for i, a in enumerate(rects):
        assert a.right <= gui.PANEL_X + gui.PANEL_W and a.bottom <= gui.HEIGHT
        for b in rects[i + 1:]:
            assert not a.colliderect(b)


def test_figurines_replace_piece_letters_only() -> None:
    assert gui.figurine("Nf3") == "♞f3"
    assert gui.figurine("Bxb5+") == "♝xb5+"
    assert gui.figurine("exd8=Q#") == "exd8=♛#"
    assert gui.figurine("e4") == "e4"
    assert gui.figurine("O-O-O") == "O-O-O"


def test_a_hint_scores_the_position_for_the_bar() -> None:
    from minimax_chess.ai.search import SearchResult
    board = new_board()
    play(board, "e2e4", None)
    move = next(m for m in board.legal if board.game.move_to_uci(m) == "e7e5")
    board.apply(("hint", board.state, SearchResult(move, 30, 4, 500, 0.2)))   # Black's view: +0.3 for Black
    assert board.shown_eval() == -30


# ---- feedback ----------------------------------------------------------------------------------------------------
def test_an_illegal_try_flashes_the_square_or_the_king_in_check() -> None:
    board = new_board()
    board.flash_illegal(28)
    assert board.flash is not None and board.flash[0] == 28
    for uci in ("f2f3", "e7e5", "g2g4", "d8h4"):   # fool's mate: White is in check (and mated)
        play(board, uci, None)
    board.flash_illegal(28)
    assert board.flash is not None and board.flash[0] == board.state.king_squares[WHITE]


def test_the_game_over_card_draws_while_fading_in_and_after(fonts: gui._Fonts) -> None:
    from minimax_chess.core.types import Outcome
    pygame.display.init()   # the buttons ask where the mouse is
    board = new_board()
    screen = pygame.Surface((gui.WIDTH, gui.HEIGHT))
    board.apply(("outcome", Outcome(BLACK, "checkmate")))
    board.outcome_t = time.monotonic() - 0.9      # half way through the fade
    gui._draw_modal(screen, board, fonts)
    board.outcome_t = time.monotonic() - 2.0      # fully in
    gui._draw_modal(screen, board, fonts)
    assert screen.get_at(gui.MODAL_REMATCH.center)[:3] != (0, 0, 0)


# ---- piece sets --------------------------------------------------------------------------------------------------
def test_the_chessnut_set_ships_with_its_licence() -> None:
    names = {p.name for p in gui.PIECE_DIR.iterdir()}
    assert {c + k + ".svg" for c in "wb" for k in "KQRBNP"} <= names
    assert {"LICENSE.txt", "COPYRIGHT.txt", "NOTICE.txt"} <= names


def test_both_piece_styles_give_all_twelve_pieces(fonts: gui._Fonts) -> None:
    for style in gui.PIECE_STYLES:
        big, small = gui._piece_sets(fonts, style)
        assert set(big) == set(small) == set("KQRBNPkqrbnp")
        assert big["K"].get_width() > small["K"].get_width()


def test_missing_svgs_fall_back_to_glyphs(fonts: gui._Fonts, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(gui, "PIECE_DIR", tmp_path)          # an empty folder: no SVG files
    big, _ = gui._piece_sets(fonts, "Chessnut")
    assert set(big) == set("KQRBNPkqrbnp")


# ---- premoves ----------------------------------------------------------------------------------------------------
def sq(name: str) -> int:
    return "abcdefgh".index(name[0]) + 8 * (int(name[1]) - 1)


def test_premove_targets_follow_the_piece_pattern_on_an_empty_board() -> None:
    board = new_board().state.board
    assert premove_names(board, "g1") == {"e2", "f3", "h3"}
    assert premove_names(board, "e2") == {"e3", "e4", "d3", "f3"}
    assert premove_names(board, "e1") == {"d1", "d2", "e2", "f2", "f1", "g1", "c1"}
    assert len(gui.premove_targets(board, sq("d1"))) == 21          # a queen on d1: rows, files and diagonals
    assert gui.premove_targets(board, sq("e4")) == set()            # an empty square


def premove_names(board: tuple[str, ...], name: str) -> set[str]:
    return {"abcdefgh"[t % 8] + str(t // 8 + 1) for t in gui.premove_targets(board, sq(name))}


def human_board() -> gui._Board:
    board = new_board()
    board.human = WHITE
    play(board, "e2e4", None)        # now Black (the AI) is thinking
    return board


def test_a_premove_is_set_by_two_clicks_and_cancelled_by_a_third() -> None:
    board = human_board()
    assert board.can_premove(waiting=False) and not board.can_premove(waiting=True)
    board.premove_click(sq("g1"))
    assert board.pre_selected == sq("g1")
    board.premove_click(sq("f3"))
    assert board.premove == (sq("g1"), sq("f3")) and board.pre_selected is None
    board.premove_click(sq("a5"))    # an empty square that is not a target: cancel
    assert board.premove is None


def test_a_legal_premove_is_played_and_an_illegal_one_dropped() -> None:
    board = human_board()
    board.premove = (sq("g1"), sq("f3"))
    play(board, "e7e5", None)        # the AI moved; the premove survives the new position
    move = board.take_premove()
    assert move is not None and board.game.move_to_uci(move) == "g1f3" and board.premove is None
    board = human_board()
    board.premove = (sq("e1"), sq("g1"))   # castling with the bishop and knight still at home: not legal
    play(board, "e7e5", None)
    assert board.take_premove() is None and board.premove is None


def test_undo_cancels_a_premove() -> None:
    board = human_board()
    start = board.states[0]
    board.premove = (sq("g1"), sq("f3"))
    board.apply(("state", start, None))
    assert board.premove is None


# ---- AI vs Stockfish ---------------------------------------------------------------------------------------------
def test_ai_vs_stockfish_is_the_fourth_mode_card() -> None:
    assert [label for label, _ in gui.MODE_CARDS] == ["Human vs AI", "AI vs AI", "Human vs Human", "AI vs Stockfish"]
    assert gui.STOCKFISH_ELOS[0] == 1320 and len(gui.ELO_CARDS) == len(gui.STOCKFISH_ELOS) <= 4
    assert all(elo >= 1320 for elo in gui.STOCKFISH_ELOS)


def test_ai_vs_stockfish_asks_level_elo_and_side(monkeypatch: pytest.MonkeyPatch) -> None:
    titles = scripted_menu(monkeypatch, [3, 2, 1, 1])   # AI vs Stockfish, Hard, Elo 1500, our AI plays Black
    choice = gui._menu(None, None, None)  # type: ignore[arg-type]
    assert choice == (Mode.AI_VS_STOCKFISH, HARD, HARD, BLACK) and choice.elo == 1500  # type: ignore[union-attr]
    assert titles == ["Choose a mode", "Our AI's level", "Stockfish's strength", "Our AI plays"]


def test_back_walks_through_the_stockfish_pages(monkeypatch: pytest.MonkeyPatch) -> None:
    # side -> Back -> Elo -> Back -> level -> Back -> mode, then pick again
    titles = scripted_menu(monkeypatch, [3, 0, 3, gui.BACK, gui.BACK, gui.BACK, 3, 1, 0, 0])
    choice = gui._menu(None, None, None)  # type: ignore[arg-type]
    assert choice == (Mode.AI_VS_STOCKFISH, MEDIUM, MEDIUM, WHITE) and choice.elo == 1320  # type: ignore[union-attr]
    assert titles == ["Choose a mode", "Our AI's level", "Stockfish's strength", "Our AI plays", "Stockfish's strength",
                      "Our AI's level", "Choose a mode", "Our AI's level", "Stockfish's strength", "Our AI plays"]


def test_menu_choice_compares_like_the_plain_tuple() -> None:
    choice = gui.MenuChoice(Mode.AI_VS_AI, HARD, EASY, WHITE)
    assert choice == (Mode.AI_VS_AI, HARD, EASY, WHITE) and choice.elo == 1320 and len(choice) == 4


def test_run_gui_hands_the_picked_elo_to_the_game_and_keeps_it_for_a_rematch(monkeypatch: pytest.MonkeyPatch) -> None:
    menus = iter([gui.MenuChoice(Mode.AI_VS_STOCKFISH, HARD, HARD, WHITE, 1800), None])
    games: list[tuple[object, ...]] = []

    def fake_menu(screen, clock, fonts):  # type: ignore[no-untyped-def]
        return next(menus)

    def fake_play(screen, clock, game, mode, level, color, verbose, fonts, sounds, prefs, black_level):  # type: ignore[no-untyped-def]
        games.append((mode, level, color, prefs.stockfish_elo))
        prefs.rematch = len(games) == 1
        return True

    monkeypatch.setattr(gui, "_menu", fake_menu)
    monkeypatch.setattr(gui, "_play_game", fake_play)
    gui.run_gui()
    assert games == [(Mode.AI_VS_STOCKFISH, HARD, WHITE, 1800), (Mode.AI_VS_STOCKFISH, HARD, BLACK, 1800)]


def test_the_stockfish_notice_says_what_went_wrong_and_how_to_fix_it() -> None:
    from minimax_chess.players import stockfish_player as sp
    title, lines = gui.stockfish_notice(sp.StockfishNotFoundError(f"Stockfish was not found. {sp.INSTALL_HINT}"))
    assert title == "Stockfish wasn't found"
    assert lines[0] == "Stockfish was not found."          # the install hint is not repeated
    assert any("STOCKFISH_PATH" in line for line in lines) and any("apt install" in line for line in lines)
    assert gui.stockfish_notice(sp.StockfishNotExecutableError("x"))[0] == "Stockfish could not be run"
    assert gui.stockfish_notice(sp.StockfishCrashedError("x"))[0] == "Stockfish could not be started"


def test_the_notice_card_fits_and_answers_enter_and_quit(fonts: gui._Fonts) -> None:
    pygame.display.init()
    screen = pygame.display.set_mode((gui.WIDTH, gui.HEIGHT))
    title, lines = gui.stockfish_notice(gui.StockfishNotFoundError("Stockfish was not found on the PATH."))
    assert gui.NOTICE.contains(gui.NOTICE_BACK)
    assert 88 + sum(25 * len(gui._wrap(fonts.small, t, gui.NOTICE.width - 64)) + 10 for t in lines) \
        < gui.NOTICE_BACK.y - gui.NOTICE.y
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert gui._notice(screen, pygame.time.Clock(), fonts, title, lines) is True
    pygame.event.post(pygame.event.Event(pygame.QUIT))
    assert gui._notice(screen, pygame.time.Clock(), fonts, title, lines) is False


def test_wrap_keeps_every_word_and_every_line_inside_the_width(fonts: gui._Fonts) -> None:
    text = "AI vs Stockfish needs Stockfish installed separately, it is not part of this project at all"
    lines = gui._wrap(fonts.small, text, 200)
    assert " ".join(lines) == text and len(lines) > 1
    assert all(fonts.small.size(line)[0] <= 200 for line in lines)


def test_a_missing_stockfish_shows_the_notice_instead_of_crashing(fonts: gui._Fonts, tmp_path,  # type: ignore[no-untyped-def]
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    from minimax_chess.core.game import ChessGame
    pygame.display.init()
    screen = pygame.display.set_mode((gui.WIDTH, gui.HEIGHT))
    monkeypatch.setenv("STOCKFISH_PATH", str(tmp_path / "no-stockfish-here"))
    shown: list[str] = []

    def fake_notice(screen, clock, fonts, title, lines):  # type: ignore[no-untyped-def]
        shown.append(title)
        return True

    monkeypatch.setattr(gui, "_notice", fake_notice)
    assert gui._play_game(screen, pygame.time.Clock(), ChessGame(), Mode.AI_VS_STOCKFISH, EASY, WHITE, False,
                          fonts, gui.Sounds(), gui._Prefs()) is True
    assert shown == ["Stockfish wasn't found"]


@pytest.mark.skipif(os.name != "posix", reason="the fake engine launcher is a POSIX shell script")
def test_closing_the_window_stops_stockfish(fonts: gui._Fonts, tmp_path,  # type: ignore[no-untyped-def]
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    from fake_uci import install

    from minimax_chess.core.game import ChessGame
    pygame.display.init()
    screen = pygame.display.set_mode((gui.WIDTH, gui.HEIGHT))
    monkeypatch.setenv("STOCKFISH_PATH", install(tmp_path))
    monkeypatch.setenv("FAKE_UCI_MODE", "silent_go")        # Stockfish is mid-search when the window closes
    started: list[gui.StockfishPlayer] = []
    real_init = gui.StockfishPlayer.__init__

    def init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        real_init(self, *args, **kwargs)
        started.append(self)

    monkeypatch.setattr(gui.StockfishPlayer, "__init__", init)
    real_flip = pygame.display.flip
    frames = [0]

    def flip() -> None:   # let the game run a few frames (Stockfish moves first), then close the window
        real_flip()
        frames[0] += 1
        if frames[0] == 20:
            pygame.event.post(pygame.event.Event(pygame.QUIT))

    monkeypatch.setattr(pygame.display, "flip", flip)
    prefs = gui._Prefs(stockfish_elo=1000)
    assert gui._play_game(screen, pygame.time.Clock(), ChessGame(), Mode.AI_VS_STOCKFISH, EASY, BLACK, False,
                          fonts, gui.Sounds(), prefs) is False
    assert len(started) == 1 and started[0].closed and started[0].proc.returncode is not None
    assert started[0].elo == 1320


def test_stockfish_names_titles_and_results() -> None:
    from minimax_chess.core.types import Outcome
    stockfish = object.__new__(gui.StockfishPlayer)
    stockfish.elo = 1500
    ai = AIPlayer(HARD, "AI")
    assert gui._player_names(ai, stockfish, Mode.AI_VS_STOCKFISH) == ("AI · Hard", "Stockfish · 1500")
    assert gui._game_title(stockfish, ai, Mode.AI_VS_STOCKFISH) == "White: Stockfish 1500  vs  Black: AI Hard"
    board = new_board()
    board.stockfish = BLACK
    assert board.thinker() == "AI"
    play(board, "e2e4", None)
    assert board.thinker() == "Stockfish"
    board.apply(("outcome", Outcome(WHITE, "checkmate")))
    assert board.result_text() == ("Our AI won", "by checkmate")
    board.outcome = Outcome(BLACK, "checkmate")
    assert board.result_text()[0] == "Stockfish won"


def test_a_stockfish_failure_stops_the_thinking_and_is_shown(fonts: gui._Fonts) -> None:
    pygame.display.init()
    board = new_board()
    board.stockfish = WHITE
    assert board.thinking(waiting=False)
    board.apply(("failed", "Stockfish 16 exited before 'bestmove' (exit code 1)."))
    assert board.failure.startswith("Stockfish 16 exited") and not board.thinking(waiting=False)
    gui._draw_panel(pygame.Surface((gui.WIDTH, gui.HEIGHT)), board, fonts, "t", False, True)


def test_the_new_menu_cards_are_not_cut_off(fonts: gui._Fonts) -> None:
    for label, note in gui.MODE_CARDS + gui.ELO_CARDS + gui.SIDE_CARDS:
        assert fonts.small.size(note)[0] <= 500 - 96, note     # _choose cards are 500 wide, 96 px go to the badge


# ---- Neo pieces, layout additions, clocks, FEN/PGN export and visual helpers -----------------------------------
def test_the_neo_set_ships_all_twelve_pngs_and_is_default() -> None:
    assert gui.PIECE_STYLES[0] == "Neo"
    names = {p.name for p in gui.NEO_PIECE_DIR.iterdir()}
    assert {c + k + ".png" for c in "wb" for k in "kqrbnp"} <= names


def test_missing_neo_pngs_fall_back_cleanly(fonts: gui._Fonts, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(gui, "NEO_PIECE_DIR", tmp_path)
    big, small = gui._piece_sets(fonts, "Neo")
    assert set(big) == set(small) == set("KQRBNPkqrbnp")


def test_new_panel_and_moves_controls_fit_without_overlap() -> None:
    panel_btns = [gui.BTN_UNDO, gui.BTN_RESIGN, gui.BTN_HINT, gui.BTN_FLIP,
                  gui.BTN_NEW, gui.BTN_SOUND, gui.BTN_THEME, gui.BTN_PIECES]
    for i, a in enumerate(panel_btns):
        assert a.right <= gui.PANEL_X + gui.PANEL_W and a.bottom <= gui.HEIGHT
        for b in panel_btns[i + 1:]:
            assert not a.colliderect(b)
    header_btns = [gui.BTN_FEN, gui.BTN_PGN, gui.BTN_HELP]
    nav_btns = [gui.NAV_FIRST, gui.NAV_PREV, gui.NAV_NEXT, gui.NAV_LAST]
    for group in (header_btns, nav_btns):
        for i, a in enumerate(group):
            assert gui.MOVES_RECT.contains(a)
            for b in group[i + 1:]:
                assert not a.colliderect(b)


def test_format_clock_and_elapsed_clocks_follow_moves_and_undo() -> None:
    assert gui.format_clock(0) == "0:00"
    assert gui.format_clock(65.9) == "1:05"
    assert gui.format_clock(3661) == "1:01:01"
    board = new_board()
    start = board.states[0]
    board.clock_t0 = time.monotonic() - 12.0
    assert board.clock_seconds(WHITE) >= 11.5
    assert board.clock_seconds(BLACK) == 0.0
    play(board, "e2e4", None)
    assert board.clocks[WHITE] >= 11.5
    board.apply(("state", start, None))   # undo restores clock snapshot
    assert board.clocks[WHITE] == 0.0 and board.clocks[BLACK] == 0.0


def test_export_fen_and_format_pgn() -> None:
    from minimax_chess.core.types import Outcome
    board = new_board()
    assert gui.export_fen(board).startswith("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -")
    play(board, "e2e4", None)
    play(board, "e7e5", None)
    assert " b " not in gui.export_fen(board)
    board.set_view(1)
    assert " b " in gui.export_fen(board)     # FEN matches the reviewed position
    board.set_view(None)
    assert "1. e4 e5 *" in gui.format_pgn(board)
    board.apply(("outcome", Outcome(WHITE, "checkmate")))
    assert '[Result "1-0"]' in gui.format_pgn(board)
    assert gui.format_pgn(board).endswith("1. e4 e5 1-0")


def test_check_glow_and_king_badges_render_cleanly(fonts: gui._Fonts) -> None:
    from minimax_chess.core.types import Outcome
    pygame.display.init()
    glow = gui._check_glow()
    assert glow.get_size() == (gui.SQ, gui.SQ)
    board = new_board()
    for uci in ("f2f3", "e7e5", "g2g4", "d8h4"):
        play(board, uci, None)
    board.apply(("outcome", Outcome(BLACK, "checkmate")))
    board.modal_open = False      # player clicked "View board": badges should draw
    screen = pygame.Surface((gui.WIDTH, gui.HEIGHT))
    big, small = gui._piece_sets(fonts, "Neo")
    gui._draw_board(screen, board, fonts, big, False)
    gui._draw_panel(screen, board, fonts, "White vs Black", False, True, small)
    assert screen.get_at(gui.BTN_PIECES.center)[:3] != (0, 0, 0)
