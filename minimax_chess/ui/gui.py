# Written by: Mohey. Optional pygame GUI (the only file that may import pygame).
# The GUI is a thin front end: the session runs in a worker thread, GuiView sends its updates to the
# pygame main loop through a queue, and a second queue carries the player's clicks and keys back as text
# (for example "e2e4") through the HumanPlayer's input_fn. The GUI only highlights what game.actions returns.
from __future__ import annotations

import argparse
import queue
import threading
from dataclasses import dataclass, field
from typing import Final

import pygame

from minimax_chess.ai.levels import EASY, HARD, MEDIUM, Level
from minimax_chess.ai.search import SearchResult
from minimax_chess.app.session import GameSession, Mode, make_players
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import BLACK, EMPTY, FILES, WHITE, Color, Move, MoveFlag, Outcome, State
from minimax_chess.ui.cli import outcome_text

SQ: Final[int] = 80                     # square size in pixels
BX: Final[int] = 28                     # board left edge (room for the rank labels)
BY: Final[int] = 8                      # board top edge
WIDTH: Final[int] = BX + 8 * SQ + 8
HEIGHT: Final[int] = BY + 8 * SQ + 24 + 84   # board, file labels, info panel
FPS: Final[int] = 30

LIGHT: Final[tuple[int, int, int]] = (238, 238, 210)
DARK: Final[tuple[int, int, int]] = (118, 150, 86)
LAST_MOVE: Final[tuple[int, int, int]] = (246, 246, 105)
SELECTED: Final[tuple[int, int, int]] = (255, 200, 60)
TARGET: Final[tuple[int, int, int]] = (60, 60, 60)
PANEL: Final[tuple[int, int, int]] = (40, 40, 44)
TEXT: Final[tuple[int, int, int]] = (235, 235, 235)
DIM: Final[tuple[int, int, int]] = (170, 170, 175)
BUTTON: Final[tuple[int, int, int]] = (70, 90, 130)
BUTTON_HOVER: Final[tuple[int, int, int]] = (95, 120, 170)

GLYPHS: Final[str] = "♟♞♝♜♛♚"           # the solid glyphs, in pawn, knight, bishop, rook, queen, king order
PIECE_ORDER: Final[str] = "pnbrqk"       # the same order as GLYPHS (lowercase letters)
PROMOTION_KEYS: Final[dict[int, str]] = {pygame.K_q: "q", pygame.K_r: "r", pygame.K_b: "b", pygame.K_n: "n"}
FONT_NAMES: Final[str] = "dejavusans,notosanssymbols2,segoeuisymbol,applesymbols,freeserif,arial"


class GuiView:
    """A View that pushes updates to the pygame thread through a queue."""

    def __init__(self, events: queue.Queue) -> None:
        """Create a view that puts ("state" | "message" | "search" | "outcome", ...) tuples on events."""
        self._events = events

    def show_state(self, game: ChessGame, state: State, last_move: Move | None) -> None:
        """Queue the new position and the move that led to it."""
        self._events.put(("state", state, last_move))

    def show_message(self, text: str) -> None:
        """Queue a message for the info panel."""
        self._events.put(("message", text))

    def show_search_info(self, player_name: str, info: SearchResult) -> None:
        """Queue what the AI searched."""
        self._events.put(("search", player_name, info))

    def show_outcome(self, outcome: Outcome) -> None:
        """Queue how the game ended."""
        self._events.put(("outcome", outcome))


def piece_fonts() -> tuple[pygame.font.Font, bool]:
    """Return a font for the pieces and True if it has every chess glyph (False means draw letters)."""
    font = pygame.font.SysFont(FONT_NAMES, int(SQ * 0.78))
    has_glyphs = all(m is not None for m in font.metrics(GLYPHS))
    return font, has_glyphs


def _button(screen: pygame.Surface, font: pygame.font.Font, rect: pygame.Rect, label: str) -> None:
    """Draw one menu button, lit when the mouse is over it."""
    hover = rect.collidepoint(pygame.mouse.get_pos())
    pygame.draw.rect(screen, BUTTON_HOVER if hover else BUTTON, rect, border_radius=8)
    text = font.render(label, True, TEXT)
    screen.blit(text, text.get_rect(center=rect.center))


def _choose(screen: pygame.Surface, clock: pygame.time.Clock, title: str, labels: list[str]) -> int | None:
    """Show one menu page and return the index of the clicked button, or None if the window was closed."""
    big, font = pygame.font.SysFont(FONT_NAMES, 40), pygame.font.SysFont(FONT_NAMES, 26)
    rects = [pygame.Rect(WIDTH // 2 - 160, 220 + i * 70, 320, 52) for i in range(len(labels))]
    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                return None
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                for i, r in enumerate(rects):
                    if r.collidepoint(ev.pos):
                        return i
        screen.fill(PANEL)
        head = big.render("Chess AI", True, TEXT)
        screen.blit(head, head.get_rect(center=(WIDTH // 2, 100)))
        sub = font.render(title, True, DIM)
        screen.blit(sub, sub.get_rect(center=(WIDTH // 2, 170)))
        for r, label in zip(rects, labels):
            _button(screen, font, r, label)
        pygame.display.flip()
        clock.tick(FPS)


def _menu(screen: pygame.Surface, clock: pygame.time.Clock) -> tuple[Mode, Level, Color] | None:
    """Ask for the mode, the level and the colour (only the pages that apply); None if the window was closed."""
    mode_i = _choose(screen, clock, "Choose a mode", ["Human vs AI", "AI vs AI", "Human vs Human"])
    if mode_i is None:
        return None
    mode = Mode(mode_i + 1)
    level = EASY
    if mode is not Mode.HUMAN_VS_HUMAN:
        level_i = _choose(screen, clock, "Choose a level", ["Easy", "Medium", "Hard"])
        if level_i is None:
            return None
        level = (EASY, MEDIUM, HARD)[level_i]
    color = WHITE
    if mode is Mode.HUMAN_VS_AI:
        color_i = _choose(screen, clock, "Play as", ["White", "Black"])
        if color_i is None:
            return None
        color = WHITE if color_i == 0 else BLACK
    return mode, level, color


@dataclass
class _Board:
    """What the main thread knows about the game: the latest state and the player's selection."""
    game: ChessGame
    flip: bool
    verbose: bool
    state: State
    last_move: Move | None = None
    outcome: Outcome | None = None
    info: str = ""
    message: str = ""
    selected: int | None = None
    pending: tuple[int, int] | None = None          # a pawn move waiting for its promotion piece
    legal: list[Move] = field(default_factory=list)

    def targets(self) -> list[Move]:
        """Return the legal moves of the selected piece."""
        return [m for m in self.legal if m.from_sq == self.selected]

    def apply(self, event: tuple) -> None:  # type: ignore[type-arg]
        """Take one event from the worker thread into the display state."""
        kind = event[0]
        if kind == "state":
            self.state, self.last_move = event[1], event[2]
            self.legal = self.game.actions(self.state)
            self.selected = self.pending = None
            self.message = ""
        elif kind == "message":
            self.message = event[1]
        elif kind == "search":
            name, result = event[1], event[2]
            move = self.game.move_to_uci(result.move) if result.move is not None else "-"
            self.info = f"{name} played {move}"
            if self.verbose:
                self.info += f"  (depth {result.depth}, {result.nodes:,} nodes, {result.elapsed:.1f} s)"
        elif kind == "outcome":
            self.outcome = event[1]

    def square_at(self, pos: tuple[int, int]) -> int | None:
        """Return the square under a pixel position, or None if it is outside the board."""
        x, y = pos[0] - BX, pos[1] - BY
        if not (0 <= x < 8 * SQ and 0 <= y < 8 * SQ):
            return None
        col, row = x // SQ, y // SQ
        file, rank = (7 - col, row) if self.flip else (col, 7 - row)
        return rank * 8 + file

    def square_rect(self, sq: int) -> pygame.Rect:
        """Return the pixel rectangle of a square."""
        file, rank = sq % 8, sq // 8
        col, row = (7 - file, rank) if self.flip else (file, 7 - rank)
        return pygame.Rect(BX + col * SQ, BY + row * SQ, SQ, SQ)


def _draw_piece(screen: pygame.Surface, font: pygame.font.Font, glyphs: bool, piece: str, rect: pygame.Rect) -> None:
    """Draw one piece: a solid glyph (white pieces get a light fill and a dark outline) or a letter."""
    white = piece.isupper()
    face = (252, 252, 252) if white else (20, 20, 20)
    rim = (20, 20, 20) if white else (230, 230, 230)
    symbol = GLYPHS[PIECE_ORDER.index(piece.lower())] if glyphs else piece.upper()
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-2, -2), (2, 2), (-2, 2), (2, -2)):
        shadow = font.render(symbol, True, rim)
        screen.blit(shadow, shadow.get_rect(center=(rect.centerx + dx, rect.centery + dy)))
    text = font.render(symbol, True, face)
    screen.blit(text, text.get_rect(center=rect.center))


def _draw(screen: pygame.Surface, b: _Board, fonts: tuple[pygame.font.Font, bool], small: pygame.font.Font,
          waiting: bool) -> None:
    """Draw the whole window: board, highlights, labels and the info panel."""
    font, glyphs = fonts
    screen.fill(PANEL)
    for sq in range(64):
        rect = b.square_rect(sq)
        pygame.draw.rect(screen, LIGHT if (sq % 8 + sq // 8) % 2 == 1 else DARK, rect)
        if b.last_move is not None and sq in (b.last_move.from_sq, b.last_move.to_sq):
            pygame.draw.rect(screen, LAST_MOVE, rect)
        if sq == b.selected:
            pygame.draw.rect(screen, SELECTED, rect)
    for sq in range(64):
        piece = b.state.board[sq]
        if piece != EMPTY:
            _draw_piece(screen, font, glyphs, piece, b.square_rect(sq))
    for m in b.targets():
        rect = b.square_rect(m.to_sq)
        if b.state.board[m.to_sq] != EMPTY or m.flag is MoveFlag.EN_PASSANT:
            pygame.draw.circle(screen, TARGET, rect.center, SQ // 2 - 4, 4)
        else:
            pygame.draw.circle(screen, TARGET, rect.center, 10)
    for i in range(8):  # labels follow the flip
        rank, file = (i if b.flip else 7 - i), (7 - i if b.flip else i)
        screen.blit(small.render(str(rank + 1), True, DIM), (8, BY + i * SQ + SQ // 2 - 8))
        label = small.render(FILES[file], True, DIM)
        screen.blit(label, (BX + i * SQ + SQ // 2 - label.get_width() // 2, BY + 8 * SQ + 2))
    y = BY + 8 * SQ + 28
    if b.outcome is not None:
        status = outcome_text(b.outcome)
    elif b.pending is not None:
        status = "Promote to: Q, R, B or N"
    elif waiting:
        status = f"{'White' if b.state.turn is WHITE else 'Black'} to move" + ("  (check)" if b.game.in_check(b.state) else "")
    else:
        status = "AI is thinking..."
    for line, colour in ((status, TEXT), (b.message or b.info, DIM), ("U undo   R resign   Esc quit", DIM)):
        screen.blit(small.render(line, True, colour), (BX, y))
        y += 24


def _play_game(screen: pygame.Surface, clock: pygame.time.Clock, game: ChessGame, mode: Mode, level: Level,
               color: Color, verbose: bool) -> None:
    """Run one game: the session in a worker thread, the pygame loop here. Returns when the window closes."""
    events: queue.Queue = queue.Queue()  # type: ignore[type-arg]
    inbox: queue.Queue[str] = queue.Queue()
    waiting = threading.Event()  # set while the HumanPlayer is blocked on inbox

    def input_fn(prompt: str) -> str:
        waiting.set()
        return inbox.get()

    def send(text: str) -> None:
        """Hand a line to the HumanPlayer, once per turn."""
        if waiting.is_set():
            waiting.clear()
            inbox.put(text)

    white, black = make_players(mode, level, color, input_fn, GuiView(events).show_message)
    view = GuiView(events)
    session = GameSession(game, white, black, view)
    flip = mode is Mode.HUMAN_VS_AI and color is BLACK
    board = _Board(game, flip, verbose, session.state)
    board.apply(("state", session.state, None))
    fonts, small = piece_fonts(), pygame.font.SysFont(FONT_NAMES, 18)
    threading.Thread(target=session.run, daemon=True).start()

    def drain() -> None:
        while True:
            try:
                board.apply(events.get_nowait())
            except queue.Empty:
                return

    while True:
        drain()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                send("quit")
                return
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    send("quit")
                    return
                drain()
                if not waiting.is_set() or board.outcome is not None:
                    continue  # keys only count while a human is to move
                if board.pending is not None:
                    piece = PROMOTION_KEYS.get(ev.key)
                    if piece is not None:
                        src, dst = board.pending
                        send(game.move_to_uci(Move(src, dst, piece)))
                elif ev.key == pygame.K_u:
                    send("undo")
                elif ev.key == pygame.K_r:
                    send("resign")
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                drain()
                sq = board.square_at(ev.pos)
                if sq is None or not waiting.is_set() or board.outcome is not None:
                    continue
                move = next((m for m in board.targets() if m.to_sq == sq), None)
                if move is not None and board.selected is not None:
                    if move.promotion is not None:
                        board.pending = (board.selected, sq)  # ask for the piece
                    else:
                        send(game.move_to_uci(move))
                elif sq == board.selected:
                    board.selected = board.pending = None  # a second click on the piece puts it down
                elif any(m.from_sq == sq for m in board.legal):
                    board.selected, board.pending = sq, None
                # any other click is not a legal target, so nothing happens
        _draw(screen, board, fonts, small, waiting.is_set())
        pygame.display.flip()
        clock.tick(FPS)


def run_gui(verbose: bool = False) -> None:
    """Open the window, show the mode and level menu, and play one game."""
    pygame.init()
    try:
        screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Chess AI")
        clock = pygame.time.Clock()
        choice = _menu(screen, clock)
        if choice is not None:
            mode, level, color = choice
            _play_game(screen, clock, ChessGame(), mode, level, color, verbose)
    finally:
        pygame.quit()


def main(argv: list[str] | None = None) -> int:
    """Run the pygame interface and return the exit code (main.py calls this with its flags)."""
    parser = argparse.ArgumentParser(prog="gui")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--ascii", action="store_true")  # accepted and ignored: the GUI picks letters by itself
    args = parser.parse_args(argv)
    run_gui(verbose=args.verbose)
    return 0
