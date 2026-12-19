# Written by: Mohey. Tests for the Stockfish player against a fake UCI engine (tests/fake_uci.py), so CI needs no
# Stockfish: discovery, handshake, UCI_LimitStrength and UCI_Elo, move selection, errors and process cleanup.
from __future__ import annotations

import os
import pathlib
import sys
import threading
import time

import pytest
from fake_uci import install, read_log

from minimax_chess.ai.levels import EASY, HARD
from minimax_chess.ai.search import MATE, SearchResult
from minimax_chess.app.session import GameSession, Mode, make_players, make_stockfish_players
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import BLACK, WHITE, Move, Outcome, State
from minimax_chess.players import stockfish_player as sp
from minimax_chess.players.ai_player import AIPlayer
from minimax_chess.players.base import Command
from minimax_chess.players.stockfish_player import (
    ENV_VAR,
    MIN_ELO,
    StockfishCrashedError,
    StockfishError,
    StockfishNotExecutableError,
    StockfishNotFoundError,
    StockfishPlayer,
    clamp_elo,
    find_stockfish,
    option_range,
    parse_info,
)

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the fake engine launcher is a POSIX shell script")

DECLARED = [
    "id name Stockfish 17",
    "option name Hash type spin default 16 min 1 max 33554432",
    "option name UCI_LimitStrength type check default false",
    "option name UCI_Elo type spin default 1320 min 1320 max 3190",
]


@pytest.fixture
def engine(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> tuple[str, pathlib.Path]:
    """Return (path of a fake engine launcher, its command log); the fake behaves normally unless told otherwise."""
    log = tmp_path / "commands.log"
    monkeypatch.setenv("FAKE_UCI_LOG", str(log))
    monkeypatch.delenv("FAKE_UCI_MODE", raising=False)
    monkeypatch.delenv("FAKE_UCI_ELO", raising=False)
    monkeypatch.delenv("FAKE_UCI_SCORE", raising=False)
    return install(tmp_path), log


def gone(player: StockfishPlayer) -> bool:
    """Return True once the engine process has exited and been reaped (no zombie left behind)."""
    proc = player.proc
    if proc.returncode is None:
        return False
    return not os.path.exists(f"/proc/{proc.pid}") if os.path.isdir("/proc") else True


# ---- finding the executable --------------------------------------------------------------------------------------
def test_stockfish_path_wins(tmp_path: pathlib.Path) -> None:
    path = install(tmp_path, "my-stockfish")
    assert find_stockfish({ENV_VAR: path, "PATH": ""}, common=()) == path


def test_stockfish_path_may_name_a_command_on_the_path(tmp_path: pathlib.Path) -> None:
    path = install(tmp_path, "sf16")
    assert find_stockfish({ENV_VAR: "sf16", "PATH": str(tmp_path)}, common=()) == path


def test_stockfish_path_to_a_missing_file_is_reported(tmp_path: pathlib.Path) -> None:
    with pytest.raises(StockfishNotFoundError, match=ENV_VAR):
        find_stockfish({ENV_VAR: str(tmp_path / "nope"), "PATH": ""}, common=())


def test_stockfish_path_to_a_file_without_execute_permission(tmp_path: pathlib.Path) -> None:
    plain = tmp_path / "stockfish"
    plain.write_text("not a program", encoding="utf-8")
    plain.chmod(0o644)
    with pytest.raises(StockfishNotExecutableError, match="not executable"):
        find_stockfish({ENV_VAR: str(plain), "PATH": ""}, common=())


def test_the_path_is_searched_when_the_variable_is_not_set(tmp_path: pathlib.Path) -> None:
    path = install(tmp_path)
    assert find_stockfish({"PATH": str(tmp_path)}, common=()) == path


def test_common_folders_are_the_last_resort(tmp_path: pathlib.Path) -> None:
    path = install(tmp_path, "stockfish-in-games")
    assert find_stockfish({"PATH": ""}, common=(str(tmp_path / "missing"), path)) == path


def test_nothing_found_raises_a_typed_error_with_a_hint() -> None:
    with pytest.raises(StockfishNotFoundError) as info:
        find_stockfish({"PATH": ""}, common=())
    assert ENV_VAR in str(info.value) and "Install Stockfish" in str(info.value)
    assert isinstance(info.value, StockfishError)


def test_the_player_reports_a_missing_or_unrunnable_binary(tmp_path: pathlib.Path) -> None:
    with pytest.raises(StockfishNotFoundError):
        StockfishPlayer(path=str(tmp_path / "missing"))
    plain = tmp_path / "plain"
    plain.write_text("#!/bin/sh\n", encoding="utf-8")
    plain.chmod(0o644)
    with pytest.raises(StockfishNotExecutableError):
        StockfishPlayer(path=str(plain))
    with pytest.raises(StockfishNotExecutableError):
        StockfishPlayer(path=str(tmp_path))          # a folder
    garbage = tmp_path / "garbage"
    garbage.write_bytes(b"\x00\x01\x02 not an executable format")
    garbage.chmod(0o755)
    with pytest.raises(StockfishNotExecutableError):
        StockfishPlayer(path=str(garbage))


def test_without_a_path_the_player_uses_find_stockfish(engine: tuple[str, pathlib.Path],
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_VAR, engine[0])
    with StockfishPlayer() as player:
        assert player.path == engine[0] and player.engine_name == "FakeFish 1"


# ---- UCI_Elo range ---------------------------------------------------------------------------------------------
def test_option_range_reads_spin_options_only() -> None:
    assert option_range("UCI_Elo", DECLARED) == (1320, 3190)
    assert option_range("UCI_LimitStrength", DECLARED) is None
    assert option_range("UCI_Elo", ["option name Hash type spin default 1 min 1 max 9"]) is None


def test_clamp_elo_uses_the_floor_and_the_declared_range() -> None:
    assert clamp_elo(1000, DECLARED) == 1320
    assert clamp_elo(1500, DECLARED) == 1500
    assert clamp_elo(9000, DECLARED) == 3190
    assert clamp_elo(1320, ["option name UCI_Elo type spin default 1500 min 1500 max 2000"]) == 1500
    assert clamp_elo(1000, ["option name UCI_Elo type spin default 0 min 0 max 2000"]) == MIN_ELO   # floor 1320
    assert clamp_elo(900, []) == MIN_ELO                     # no range declared: only the floor


# ---- info lines ----------------------------------------------------------------------------------------------------
def test_parse_info_reads_depth_score_and_nodes() -> None:
    assert parse_info("info depth 12 seldepth 18 multipv 1 score cp -37 nodes 98765 nps 1 pv e7e5") == (12, -37, 98765)
    assert parse_info("info string NNUE evaluation enabled") == (None, None, None)
    assert parse_info("info depth 3 score cp 20 lowerbound nodes 7") == (3, 20, 7)


def test_parse_info_turns_mates_into_mate_scores() -> None:
    assert parse_info("info depth 9 score mate 3 nodes 1")[1] == MATE - 5      # mate in 3 moves = 5 plies
    assert parse_info("info depth 9 score mate 1 nodes 1")[1] == MATE - 1
    assert parse_info("info depth 9 score mate -2 nodes 1")[1] == -(MATE - 4)  # mated in 2 moves = 4 plies


# ---- handshake ---------------------------------------------------------------------------------------------------
def test_the_handshake_limits_strength_and_sets_the_elo(engine: tuple[str, pathlib.Path]) -> None:
    path, log = engine
    with StockfishPlayer(path=path) as player:
        assert player.elo == 1320 and player.engine_name == "FakeFish 1"
    lines = read_log(log)
    assert lines == ["uci", "setoption name Threads value 1", "setoption name UCI_LimitStrength value true",
                         "setoption name UCI_Elo value 1320", "ucinewgame", "isready", "quit"]


@pytest.mark.parametrize(("declared", "requested", "sent"), [
    ("1320 3190", 1000, 1320),     # below Stockfish's floor
    ("1320 3190", 1800, 1800),
    ("1320 3190", 4000, 3190),     # above the declared maximum
    ("1500 2000", 1320, 1500),     # an engine whose own minimum is higher than 1320
    ("1000 2850", 1100, 1320),     # an engine that allows less: the floor still holds
    ("none", 1000, 1320),          # no UCI_Elo option declared
])
def test_the_elo_sent_is_clamped(engine: tuple[str, pathlib.Path], monkeypatch: pytest.MonkeyPatch,
                                 declared: str, requested: int, sent: int) -> None:
    monkeypatch.setenv("FAKE_UCI_ELO", declared)
    path, log = engine
    with StockfishPlayer(requested, path=path) as player:
        assert player.elo == sent and player.requested_elo == requested
    assert f"setoption name UCI_Elo value {sent}" in read_log(log)


def test_a_missing_uciok_times_out_and_the_process_is_stopped(engine: tuple[str, pathlib.Path],
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_MODE", "no_uciok")
    started: list[StockfishPlayer] = []
    real_spawn = StockfishPlayer._spawn

    def spawn(self: StockfishPlayer):  # type: ignore[no-untyped-def]
        started.append(self)
        return real_spawn(self)

    monkeypatch.setattr(StockfishPlayer, "_spawn", spawn)
    with pytest.raises(StockfishError, match="uciok") as info:
        StockfishPlayer(path=engine[0], handshake_seconds=0.5)
    assert not isinstance(info.value, StockfishCrashedError)
    assert started and gone(started[0])


def test_an_engine_that_exits_at_once_is_a_crash(engine: tuple[str, pathlib.Path],
                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_MODE", "crash_at_start")
    with pytest.raises(StockfishCrashedError, match="exit code 3"):
        StockfishPlayer(path=engine[0])


# ---- moves -------------------------------------------------------------------------------------------------------
def first_move(game: ChessGame, state: State) -> str:
    """The move the fake engine picks: the first legal move in UCI order."""
    return sorted(game.move_to_uci(m) for m in game.actions(state))[0]


def test_get_move_sends_the_position_and_movetime_and_returns_a_legal_move(engine: tuple[str, pathlib.Path]) -> None:
    path, log = engine
    game = ChessGame()
    state = game.result(game.initial_state(), game.uci_to_move(game.initial_state(), "e2e4"))
    with StockfishPlayer(movetime_ms=250, path=path) as player:
        move = player.get_move(game, state)
        assert isinstance(move, Move) and move in game.actions(state)
        assert game.move_to_uci(move) == first_move(game, state)
        lines = read_log(log)
    assert f"position fen {game.to_fen(state)}" in lines
    assert lines[lines.index(f"position fen {game.to_fen(state)}") + 1] == "go movetime 250"


def test_get_move_keeps_the_deepest_search_info(engine: tuple[str, pathlib.Path]) -> None:
    game = ChessGame()
    with StockfishPlayer(path=engine[0]) as player:
        move = player.get_move(game, game.initial_state())
        result = player.last_result
    assert isinstance(result, SearchResult)
    assert (result.move, result.score, result.depth, result.nodes) == (move, 34, 7, 4321)
    assert result.elapsed >= 0


def test_a_mate_score_reaches_the_search_result(engine: tuple[str, pathlib.Path],
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_SCORE", "mate -2")
    game = ChessGame()
    with StockfishPlayer(path=engine[0]) as player:
        player.get_move(game, game.initial_state())
        assert player.last_result is not None and player.last_result.score == -(MATE - 4)


def test_an_illegal_bestmove_is_an_error(engine: tuple[str, pathlib.Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_MODE", "illegal")
    game = ChessGame()
    with StockfishPlayer(path=engine[0]) as player, pytest.raises(StockfishError, match="illegal move 'e2e5'"):
        player.get_move(game, game.initial_state())


def test_a_crash_during_a_search_is_a_typed_error(engine: tuple[str, pathlib.Path],
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_MODE", "crash_on_go")
    game = ChessGame()
    player = StockfishPlayer(path=engine[0])
    with pytest.raises(StockfishCrashedError, match="exit code 4"):
        player.get_move(game, game.initial_state())
    player.close()
    assert gone(player)


def test_a_hung_search_times_out(engine: tuple[str, pathlib.Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_MODE", "silent_go")
    game = ChessGame()
    with StockfishPlayer(movetime_ms=50, path=engine[0], reply_margin=0.3) as player:
        with pytest.raises(StockfishError, match="bestmove"):
            player.get_move(game, game.initial_state())
    assert gone(player)


# ---- cleanup -----------------------------------------------------------------------------------------------------
def test_close_sends_quit_reaps_the_process_and_is_idempotent(engine: tuple[str, pathlib.Path]) -> None:
    path, log = engine
    player = StockfishPlayer(path=path)
    assert player.proc.poll() is None and not player.closed
    player.close()
    assert player.closed and gone(player) and player.proc.returncode == 0   # exited by itself on quit
    assert read_log(log)[-1] == "quit"
    player.close()
    assert read_log(log).count("quit") == 1


def test_get_move_after_close_quits_the_game(engine: tuple[str, pathlib.Path]) -> None:
    game = ChessGame()
    player = StockfishPlayer(path=engine[0])
    player.close()
    assert player.get_move(game, game.initial_state()) is Command.QUIT


def test_closing_while_it_thinks_quits_instead_of_raising(engine: tuple[str, pathlib.Path],
                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_MODE", "silent_go")
    game = ChessGame()
    player = StockfishPlayer(movetime_ms=5000, path=engine[0])
    answer: list[object] = []
    thread = threading.Thread(target=lambda: answer.append(player.get_move(game, game.initial_state())))
    thread.start()
    time.sleep(0.3)
    player.close()
    thread.join(5)
    assert answer == [Command.QUIT] and gone(player)


def test_an_engine_that_ignores_quit_and_sigterm_is_killed(engine: tuple[str, pathlib.Path],
                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FAKE_UCI_MODE", "ignore_quit")
    monkeypatch.setattr(sp, "QUIT_SECONDS", 0.3)
    player = StockfishPlayer(path=engine[0])
    t0 = time.monotonic()
    player.close()
    assert gone(player) and player.proc.returncode == -9 and time.monotonic() - t0 < 3


def test_the_with_block_closes_the_engine(engine: tuple[str, pathlib.Path]) -> None:
    with StockfishPlayer(path=engine[0]) as player:
        pass
    assert player.closed and gone(player)


# ---- the session ---------------------------------------------------------------------------------------------------
class RecordingView:
    """A View that remembers the search info it is shown."""

    def __init__(self) -> None:
        self.searches: list[str] = []

    def show_state(self, game: ChessGame, state: State, last_move: Move | None) -> None:
        pass

    def show_message(self, text: str) -> None:
        pass

    def show_search_info(self, player_name: str, info: SearchResult) -> None:
        self.searches.append(player_name)

    def show_outcome(self, outcome: Outcome) -> None:
        pass


@pytest.mark.parametrize("ai_color", [WHITE, BLACK])
def test_make_stockfish_players_puts_our_ai_on_its_side(engine: tuple[str, pathlib.Path], ai_color: object) -> None:
    white, black = make_stockfish_players(EASY, ai_color, 1000, path=engine[0])   # type: ignore[arg-type]
    ai, stockfish = (white, black) if ai_color is WHITE else (black, white)
    try:
        assert isinstance(ai, AIPlayer) and ai.level is EASY
        assert isinstance(stockfish, StockfishPlayer) and stockfish.elo == MIN_ELO
        assert stockfish.movetime_ms == 500          # the same time per move as our Easy level
    finally:
        stockfish.close()  # type: ignore[union-attr]


def test_stockfish_movetime_follows_the_level_unless_given(engine: tuple[str, pathlib.Path]) -> None:
    _, stockfish = make_stockfish_players(HARD, WHITE, path=engine[0])
    with stockfish:  # type: ignore[attr-defined]
        assert stockfish.movetime_ms == 2000         # type: ignore[attr-defined]
    _, stockfish = make_stockfish_players(HARD, WHITE, movetime_ms=300, path=engine[0])
    with stockfish:  # type: ignore[attr-defined]
        assert stockfish.movetime_ms == 300          # type: ignore[attr-defined]


def test_a_session_plays_our_ai_against_stockfish(engine: tuple[str, pathlib.Path]) -> None:
    white, black = make_stockfish_players(EASY, WHITE, movetime_ms=50, path=engine[0])
    view = RecordingView()
    session = GameSession(ChessGame(), white, black, view)
    try:
        for _ in range(4):
            assert session.play_turn()
    finally:
        black.close()  # type: ignore[attr-defined]
    assert len(session.moves) == 4
    assert view.searches == ["AI", "Stockfish", "AI", "Stockfish"]
    assert session.play_turn()                 # our AI still moves
    assert not session.play_turn()             # the closed Stockfish quits the game
    assert session.outcome is None


def test_make_players_points_to_make_stockfish_players() -> None:
    with pytest.raises(ValueError, match="make_stockfish_players"):
        make_players(Mode.AI_VS_STOCKFISH, EASY, WHITE)


# ---- the real engine (only where it is installed; CI skips this) -------------------------------------------------
def _real_stockfish() -> str | None:
    try:
        return find_stockfish()
    except StockfishError:
        return None


@pytest.mark.skipif(_real_stockfish() is None, reason="Stockfish is not installed")
def test_real_stockfish_plays_a_legal_move_at_its_lowest_strength() -> None:
    game = ChessGame()
    with StockfishPlayer(1000, movetime_ms=100) as player:
        assert player.elo >= MIN_ELO
        move = player.get_move(game, game.initial_state())
        assert move in game.actions(game.initial_state())
    assert gone(player)
