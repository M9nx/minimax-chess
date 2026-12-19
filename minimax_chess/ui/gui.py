# Written by: Mohey. Optional pygame GUI (the only file that may import pygame).
# The GUI is a thin front end: the session runs in a worker thread, GuiView sends its updates to the
# pygame main loop through a queue, and a second queue carries the player's clicks and keys back as text
# (for example "e2e4") through the HumanPlayer's input_fn. The GUI only highlights what game.actions returns.
# Pieces default to the Neo PNG set (from adityaanilraut/Chess-engine/Images), with the Chessnut SVG set
# (Apache-2.0, by Alexis Luengas, in ui/pieces/chessnut with its licence) and Unicode glyphs as alternatives
# (P or the Pieces button switches). Every sound is synthesised here from sine waves.
# AI vs Stockfish runs an external Stockfish through players/stockfish_player.py; this file only owns its lifetime.
from __future__ import annotations

import argparse
import io
import math
import os
import queue
import random
import re
import threading
import time
from array import array
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final

import pygame

from minimax_chess.ai.levels import EASY, HARD, MEDIUM, Level
from minimax_chess.ai.search import MATE, SearchResult, alphabeta_search
from minimax_chess.ai.tt import TranspositionTable
from minimax_chess.app.session import GameSession, Mode, make_players, make_stockfish_players
from minimax_chess.core.fen import to_fen
from minimax_chess.core.game import ChessGame
from minimax_chess.core.types import (
    BLACK,
    BLACK_PIECES,
    EMPTY,
    FILES,
    WHITE,
    WHITE_PIECES,
    Color,
    Move,
    MoveFlag,
    Outcome,
    State,
)
from minimax_chess.players.ai_player import AIPlayer
from minimax_chess.players.stockfish_player import (
    DEFAULT_ELO,
    ENV_VAR,
    INSTALL_HINT,
    MIN_ELO,
    StockfishError,
    StockfishNotExecutableError,
    StockfishNotFoundError,
    StockfishPlayer,
)

Rgb = tuple[int, int, int]

# ---- layout ---------------------------------------------------------------------------------------------
SQ: Final[int] = 80                                  # square size in pixels
BAR_H: Final[int] = 46                               # height of a player bar
FRAME: Final[int] = 12                               # width of the frame around the board
MARGIN: Final[int] = 28
TOP_Y: Final[int] = 16                               # top edge of the top player bar
EVAL_W: Final[int] = 34                              # width of the evaluation bar left of the board
EVAL_X: Final[int] = MARGIN
BAR_X: Final[int] = EVAL_X + EVAL_W + 12
BOARD_X: Final[int] = BAR_X + FRAME
BOARD_Y: Final[int] = TOP_Y + BAR_H + 8 + FRAME
BAR_W: Final[int] = 8 * SQ + 2 * FRAME               # the bars and the frame share this width
BOTTOM_Y: Final[int] = BOARD_Y + 8 * SQ + FRAME + 8  # top edge of the bottom player bar
PANEL_X: Final[int] = BAR_X + BAR_W + 28
PANEL_W: Final[int] = 330
WIDTH: Final[int] = PANEL_X + PANEL_W + MARGIN
HEIGHT: Final[int] = BOTTOM_Y + BAR_H + 16
FPS: Final[int] = 60
SLIDE_SECONDS: Final[float] = 0.16
FLASH_SECONDS: Final[float] = 0.5                    # the red flash after an illegal move
SHADOW_PAD: Final[int] = 16

MOVES_RECT: Final[pygame.Rect] = pygame.Rect(PANEL_X, 90, PANEL_W, 366)
NAV_H: Final[int] = 38                               # height of the playback bar at the bottom of the moves card
BTN_HELP: Final[pygame.Rect] = pygame.Rect(MOVES_RECT.right - 42, MOVES_RECT.y + 9, 28, 26)
BTN_PGN: Final[pygame.Rect] = pygame.Rect(BTN_HELP.x - 54, MOVES_RECT.y + 9, 48, 26)
BTN_FEN: Final[pygame.Rect] = pygame.Rect(BTN_PGN.x - 52, MOVES_RECT.y + 9, 46, 26)
_NAV_GAP: Final[int] = 6
_NAV_W: Final[int] = (MOVES_RECT.width - 24 - 3 * _NAV_GAP) // 4
_NAV_Y: Final[int] = MOVES_RECT.bottom - NAV_H + 6
NAV_FIRST: Final[pygame.Rect] = pygame.Rect(MOVES_RECT.x + 12, _NAV_Y, _NAV_W, 26)
NAV_PREV: Final[pygame.Rect] = pygame.Rect(NAV_FIRST.right + _NAV_GAP, _NAV_Y, _NAV_W, 26)
NAV_NEXT: Final[pygame.Rect] = pygame.Rect(NAV_PREV.right + _NAV_GAP, _NAV_Y, _NAV_W, 26)
NAV_LAST: Final[pygame.Rect] = pygame.Rect(NAV_NEXT.right + _NAV_GAP, _NAV_Y, _NAV_W, 26)
STATUS_RECT: Final[pygame.Rect] = pygame.Rect(PANEL_X, 468, PANEL_W, 118)
BTN_W: Final[int] = (PANEL_W - 10) // 2
BTN_UNDO: Final[pygame.Rect] = pygame.Rect(PANEL_X, 600, BTN_W, 50)
BTN_RESIGN: Final[pygame.Rect] = pygame.Rect(PANEL_X + BTN_W + 10, 600, BTN_W, 50)
BTN_HINT: Final[pygame.Rect] = pygame.Rect(PANEL_X, 660, BTN_W, 50)        # Hint, or Step in AI vs AI
BTN_FLIP: Final[pygame.Rect] = pygame.Rect(PANEL_X + BTN_W + 10, 660, BTN_W, 50)
BTN_NEW: Final[pygame.Rect] = pygame.Rect(PANEL_X, 720, BTN_W, 50)
ICON_W: Final[int] = (BTN_W - 16) // 3
BTN_SOUND: Final[pygame.Rect] = pygame.Rect(PANEL_X + BTN_W + 10, 720, ICON_W, 50)
BTN_THEME: Final[pygame.Rect] = pygame.Rect(BTN_SOUND.right + 8, 720, ICON_W, 50)
BTN_PIECES: Final[pygame.Rect] = pygame.Rect(BTN_THEME.right + 8, 720, BTN_W - 2 * ICON_W - 16, 50)
MODAL: Final[pygame.Rect] = pygame.Rect(BOARD_X + 4 * SQ - 210, BOARD_Y + 4 * SQ - 165, 420, 330)
MODAL_REMATCH: Final[pygame.Rect] = pygame.Rect(MODAL.x + 24, MODAL.bottom - 146, MODAL.width - 48, 52)
MODAL_NEW: Final[pygame.Rect] = pygame.Rect(MODAL.x + 24, MODAL.bottom - 80, 178, 52)
MODAL_CLOSE: Final[pygame.Rect] = pygame.Rect(MODAL.right - 202, MODAL.bottom - 80, 178, 52)

# ---- colours: the chess.com dark grey page, raised cards and the green accent -----------------------------
BG: Final[Rgb] = (49, 46, 43)
BG_TOP: Final[Rgb] = (54, 51, 48)
BG_BOTTOM: Final[Rgb] = (44, 41, 38)
PANEL: Final[Rgb] = (38, 37, 34)               # card surface
CARD_RAISED: Final[Rgb] = (54, 52, 48)
FRAME_FILL: Final[Rgb] = (38, 37, 34)
BORDER: Final[Rgb] = (66, 64, 60)              # a 1 px line around cards
LIGHT: Final[Rgb] = (238, 238, 210)
DARK: Final[Rgb] = (118, 150, 86)
TEXT: Final[Rgb] = (255, 255, 255)
DIM: Final[Rgb] = (186, 184, 180)              # secondary text
MUTED: Final[Rgb] = (150, 148, 144)            # captions, 5:1 on the card surface
GREEN: Final[Rgb] = (129, 182, 76)
GREEN_EDGE: Final[Rgb] = (69, 117, 37)
GREY: Final[Rgb] = (68, 66, 62)
GREY_HOVER: Final[Rgb] = (86, 84, 79)
BTN_EDGE: Final[Rgb] = (30, 29, 27)
RED: Final[Rgb] = (214, 69, 65)
AMBER: Final[Rgb] = (240, 180, 90)
BLUE: Final[Rgb] = (96, 150, 230)
THEMES: Final[tuple[tuple[str, Rgb, Rgb], ...]] = (     # (name, light square, dark square)
    ("Green", (238, 238, 210), (118, 150, 86)),
    ("Brown", (240, 217, 181), (181, 136, 99)),
    ("Blue", (222, 227, 230), (140, 162, 173)),
    ("Red", (240, 222, 214), (176, 84, 80)),
    ("Midnight", (196, 206, 218), (94, 114, 138)),
    ("Walnut", (232, 210, 178), (154, 108, 72)),
)

# ---- pieces ------------------------------------------------------------------------------------------------
GLYPHS: Final[str] = "♟♞♝♜♛♚"           # the solid glyphs, in pawn, knight, bishop, rook, queen, king order
PIECE_ORDER: Final[str] = "pnbrqk"       # the same order as GLYPHS (lowercase letters)
START_COUNTS: Final[dict[str, int]] = dict(zip(PIECE_ORDER, (8, 2, 2, 2, 1, 1)))
POINTS: Final[dict[str, int]] = dict(zip(PIECE_ORDER, (1, 3, 3, 5, 9, 0)))
PROMOTION_KEYS: Final[dict[int, str]] = {pygame.K_q: "q", pygame.K_r: "r", pygame.K_b: "b", pygame.K_n: "n"}
PROMOTION_ORDER: Final[str] = "qrbn"
DELAYS: Final[tuple[float, ...]] = (0.0, 0.5, 1.0)   # seconds between moves in AI vs AI (the Delay button cycles them)
LAST_TINT: Final[tuple[int, int, int, int]] = (246, 246, 105, 145)   # translucent highlight over the last move
LAST_EDGE: Final[Rgb] = (232, 198, 42)
PREMOVE_TINT: Final[tuple[int, int, int, int]] = (52, 84, 150, 120)   # the squares of a waiting premove
MARK_RED: Final[tuple[int, int, int, int]] = (235, 97, 80, 205)   # a right-clicked square
ARROW_COLOURS: Final[dict[str, tuple[int, int, int, int]]] = {   # right-drag arrows: plain, with Shift, with Ctrl
    "orange": (255, 170, 0, 200), "green": (110, 190, 60, 200), "blue": (60, 150, 235, 200)}
HINT_LEVEL: Final[Level] = HARD   # the search a Hint runs: the strongest level (depth up to 5, at most 2 s)
NEO_PIECE_DIR: Final[Path] = Path(__file__).parent / "pieces" / "neo"   # PNG piece set (adityaanilraut/Chess-engine)
PIECE_DIR: Final[Path] = Path(__file__).parent / "pieces" / "chessnut"   # the SVG piece set and its licence
PIECE_STYLES: Final[tuple[str, ...]] = ("Neo", "Chessnut", "Glyphs")
FONT_NAMES: Final[str] = "dejavusans,notosanssymbols2,segoeuisymbol,applesymbols,freeserif,arial"


class _Stop(Exception):
    """Raised inside the worker thread when the window has left the game, so the old session ends."""


class GuiView:
    """A View that pushes updates to the pygame thread through a queue."""

    def __init__(self, events: queue.Queue, stop: threading.Event | None = None,  # type: ignore[type-arg]
                 pace: _Pace | None = None) -> None:
        """Create a view that puts ("state" | "message" | "search" | "outcome", ...) tuples on events.

        With a pace (AI vs AI), the worker thread waits there after each move: the delay, then while paused.
        """
        self._events = events
        self._stop = stop
        self._pace = pace

    def _put(self, event: tuple) -> None:  # type: ignore[type-arg]
        """Queue an event, or end the worker thread if the game was abandoned."""
        if self._stop is not None and self._stop.is_set():
            raise _Stop
        self._events.put(event)

    def show_state(self, game: ChessGame, state: State, last_move: Move | None) -> None:
        """Queue the new position and the move that led to it, then wait if AI vs AI is paced."""
        self._put(("state", state, last_move))
        if self._pace is not None:
            self._pace.wait(self._stop)

    def show_message(self, text: str) -> None:
        """Queue a message for the info panel."""
        self._put(("message", text))

    def show_search_info(self, player_name: str, info: SearchResult) -> None:
        """Queue what the AI searched."""
        self._put(("search", player_name, info))

    def show_outcome(self, outcome: Outcome) -> None:
        """Queue how the game ended."""
        self._put(("outcome", outcome))


# ---- sounds ------------------------------------------------------------------------------------------------
RATE: Final[int] = 44100


def _thud(freq: float, seconds: float, decay: float, click: float, rng: random.Random) -> list[float]:
    """Return a short wooden knock: a decaying low tone plus a burst of noise at the start."""
    out = []
    for i in range(int(RATE * seconds)):
        t = i / RATE
        body = math.sin(2 * math.pi * freq * t) + 0.5 * math.sin(math.pi * freq * t)
        out.append(0.55 * body * math.exp(-t * decay) + click * (rng.random() * 2 - 1) * math.exp(-t * 500))
    return out


def _bell(freq: float, seconds: float, decay: float, gain: float = 0.35) -> list[float]:
    """Return a soft ringing tone."""
    return [gain * math.sin(2 * math.pi * freq * (i / RATE)) * math.exp(-(i / RATE) * decay)
            for i in range(int(RATE * seconds))]


def _mix(*parts: tuple[float, list[float]]) -> list[float]:
    """Return the parts (start time in seconds, samples) added together on one timeline."""
    length = max(int(start * RATE) + len(wave) for start, wave in parts)
    out = [0.0] * length
    for start, wave in parts:
        offset = int(start * RATE)
        for i, v in enumerate(wave):
            out[offset + i] += v
    return out


def _swoop(f0: float, f1: float, seconds: float, gain: float = 0.4) -> list[float]:
    """Return a tone that glides from f0 to f1 Hz and fades out."""
    out, phase, n = [], 0.0, int(RATE * seconds)
    for i in range(n):
        phase += 2 * math.pi * (f0 + (f1 - f0) * i / n) / RATE
        out.append(gain * math.sin(phase) * (1 - i / n) ** 2)
    return out


def _to_sound(wave: list[float], volume: float = 0.8) -> pygame.mixer.Sound:
    """Return a mixer Sound (16-bit mono) made from float samples."""
    data = array("h", (int(max(-1.0, min(1.0, v * volume)) * 32767) for v in wave))
    return pygame.mixer.Sound(buffer=data.tobytes())


def _synthesise() -> dict[str, pygame.mixer.Sound]:
    """Return every effect by name: move, capture, castle, check, promote, end and start."""
    rng = random.Random(7)
    move = _thud(190, 0.14, 38, 0.30, rng)
    capture = _mix((0.0, _thud(150, 0.2, 26, 0.65, rng)), (0.0, _thud(300, 0.12, 60, 0.3, rng)))
    return {
        "move": _to_sound(move),
        "capture": _to_sound(capture, 0.9),
        "castle": _to_sound(_mix((0.0, move), (0.11, _thud(210, 0.14, 38, 0.3, rng)))),
        "check": _to_sound(_mix((0.0, move), (0.02, _bell(1320, 0.3, 14)), (0.12, _bell(990, 0.35, 12)))),
        "promote": _to_sound(_mix((0.0, _bell(523, 0.25, 10)), (0.08, _bell(659, 0.25, 10)),
                                  (0.16, _bell(784, 0.4, 8)))),
        "end": _to_sound(_mix((0.0, _bell(523, 0.5, 5)), (0.0, _bell(659, 0.5, 5)), (0.0, _bell(784, 0.7, 4)),
                              (0.0, _thud(120, 0.3, 14, 0.2, rng)))),
        "start": _to_sound(_mix((0.0, _bell(392, 0.3, 9)), (0.12, _bell(587, 0.5, 7)))),
        "undo": _to_sound(_swoop(720, 360, 0.13)),
        "illegal": _to_sound(_mix((0.0, _thud(95, 0.16, 30, 0.12, rng)), (0.07, _thud(80, 0.18, 30, 0.12, rng)))),
        "win": _to_sound(_mix(*[(0.09 * i, _bell(f, 0.6, 6)) for i, f in enumerate((523, 659, 784, 1047))])),
        "lose": _to_sound(_mix(*[(0.17 * i, _bell(f, 0.7, 5, 0.3)) for i, f in enumerate((440, 349, 294, 220))])),
        "draw": _to_sound(_mix((0.0, _bell(494, 0.6, 6)), (0.0, _bell(370, 0.6, 6)), (0.0, _thud(130, 0.25, 16, 0.15, rng)))),
    }


class Sounds:
    """Synthesised sound effects; silent when no audio device is available."""

    def __init__(self) -> None:
        """Open the mixer in mono and build the effects (no files are read)."""
        self.enabled = True
        self._bank: dict[str, pygame.mixer.Sound] = {}
        try:
            pygame.mixer.quit()
            pygame.mixer.init(frequency=RATE, size=-16, channels=1)
            self._bank = _synthesise()
        except pygame.error:
            self._bank = {}

    def play(self, name: str) -> None:
        """Play one effect if sound is on and available."""
        if self.enabled and name in self._bank:
            self._bank[name].play()

    def toggle(self) -> bool:
        """Switch sound on or off and return the new state."""
        self.enabled = not self.enabled
        return self.enabled


def sound_for(game: ChessGame, state: State, move: Move | None) -> str:
    """Return the name of the effect for a move that led to state."""
    if move is None:
        return "move"
    if game.in_check(state):
        return "check"
    if move.flag in (MoveFlag.CASTLE_KING, MoveFlag.CASTLE_QUEEN):
        return "castle"
    if move.promotion is not None:
        return "promote"
    if move.flag is MoveFlag.CAPTURE or move.flag is MoveFlag.EN_PASSANT:
        return "capture"
    return "move"


def end_sound(outcome: Outcome, human: Color | None) -> str:
    """Return the effect for a finished game: win or lose for the human, draw, or a plain end for spectators."""
    if outcome.winner is None:
        return "draw"
    if human is None:
        return "end"
    return "win" if outcome.winner == human else "lose"


# ---- drawing helpers -----------------------------------------------------------------------------------------
@dataclass
class _Fonts:
    """Every font the window uses, from the largest heading down to the smallest caption."""
    piece: pygame.font.Font
    small_piece: pygame.font.Font
    has_glyphs: bool
    title: pygame.font.Font      # 46 bold: the game-over headline
    ui: pygame.font.Font         # 21: move list
    bold: pygame.font.Font       # 23 bold: names, buttons, status
    coord: pygame.font.Font      # 16 bold: board coordinates
    small: pygame.font.Font      # 17: secondary lines
    display: pygame.font.Font    # 54 bold: menu title
    head: pygame.font.Font       # 26 bold: panel and menu headings
    caption: pygame.font.Font    # 15: hints
    label: pygame.font.Font      # 13 bold: small upper-case section labels


def _load_fonts() -> _Fonts:
    """Load the fonts and test whether the piece font has the chess glyphs."""
    piece = pygame.font.SysFont(FONT_NAMES, int(SQ * 0.8))
    has = all(m is not None for m in piece.metrics(GLYPHS))

    def font(size: int, bold: bool = False) -> pygame.font.Font:
        return pygame.font.SysFont(FONT_NAMES, size, bold=bold)

    return _Fonts(piece, font(28), has, font(46, True), font(21), font(23, True), font(16, True), font(17),
                  font(54, True), font(26, True), font(15), font(13, True))


def _piece_surface(font: pygame.font.Font, glyphs: bool, piece: str) -> pygame.Surface:
    """Return one piece as a surface: a solid glyph (or letter) with a contrasting outline."""
    white = piece.isupper()
    face, rim = ((252, 252, 252), (25, 25, 25)) if white else ((28, 28, 28), (235, 235, 235))
    symbol = GLYPHS[PIECE_ORDER.index(piece.lower())] if glyphs else piece.upper()
    body = font.render(symbol, True, face)
    outline = font.render(symbol, True, rim)
    pad = 3
    surf = pygame.Surface((body.get_width() + 2 * pad, body.get_height() + 2 * pad), pygame.SRCALPHA)
    for dx in (-2, 0, 2):
        for dy in (-2, 0, 2):
            if dx or dy:
                surf.blit(outline, (pad + dx, pad + dy))
    surf.blit(body, (pad, pad))
    return surf


def _png_piece(piece: str, size: int) -> pygame.Surface:
    """Load one Neo PNG piece (from adityaanilraut/Chess-engine/Images) smoothly scaled to size x size pixels."""
    name = ("w" if piece.isupper() else "b") + piece.lower() + ".png"
    raw = pygame.image.load(str(NEO_PIECE_DIR / name))
    return pygame.transform.smoothscale(raw, (size, size))


def _svg_piece(piece: str, size: int) -> pygame.Surface:
    """Load one Chessnut SVG piece rendered at size x size pixels (the file's width and height are set on loading)."""
    name = ("w" if piece.isupper() else "b") + piece.upper() + ".svg"
    data = (PIECE_DIR / name).read_bytes()
    data = re.sub(rb'width="[^"]*"', f'width="{size}px"'.encode(), data, count=1)
    data = re.sub(rb'height="[^"]*"', f'height="{size}px"'.encode(), data, count=1)
    return pygame.image.load(io.BytesIO(data), name)


def _piece_sets(fonts: _Fonts, style: str = "Neo") -> tuple[dict[str, pygame.Surface], dict[str, pygame.Surface]]:
    """Return the large and the small surface of every piece letter, in the style asked for.

    "Neo" uses the PNG set; "Chessnut" uses the SVG set. If a graphical set cannot be loaded (files missing, or no
    SVG support in this pygame build), it falls back cleanly so the GUI always starts.
    """
    letters = WHITE_PIECES + BLACK_PIECES
    if style == "Neo":
        try:
            big = {p: _png_piece(p, int(SQ * 0.96)) for p in letters}
            small = {p: _png_piece(p, 36) for p in letters}
            return big, small
        except (pygame.error, OSError):
            style = "Chessnut"
    if style == "Chessnut":
        try:
            big = {p: _svg_piece(p, int(SQ * 0.86)) for p in letters}
            small = {p: _svg_piece(p, 32) for p in letters}
            return big, small
        except (pygame.error, OSError):
            pass
    big = {p: _piece_surface(fonts.piece, fonts.has_glyphs, p) for p in letters}
    small = {p: _piece_surface(fonts.small_piece, fonts.has_glyphs, p) for p in letters}
    return big, small


def _text(screen: pygame.Surface, font: pygame.font.Font, text: str, colour: Rgb, pos: tuple[int, int],
          center: bool = False, width: int | None = None) -> None:
    """Draw one line of text at pos (its top-left corner, or its middle if center), cut with ... to fit width."""
    if width is not None and font.size(text)[0] > width:
        while text and font.size(text + "...")[0] > width:
            text = text[:-1]
        text += "..."
    surf = font.render(text, True, colour)
    screen.blit(surf, surf.get_rect(center=pos) if center else pos)


def _button(screen: pygame.Surface, font: pygame.font.Font, rect: pygame.Rect, label: str, enabled: bool = True,
            primary: bool = False, danger: bool = False) -> None:
    """Draw a raised rounded button: lit under the mouse, pressed in while the mouse button is down, flat if disabled."""
    if not enabled:
        pygame.draw.rect(screen, (46, 45, 42), rect, border_radius=10)
        _text(screen, font, label, (112, 110, 106), rect.center, center=True)
        return
    hover = rect.collidepoint(pygame.mouse.get_pos())
    pressed = hover and pygame.mouse.get_pressed()[0]
    if danger:
        face, edge = RED, (130, 38, 36)
    elif primary:
        face, edge = ((150, 205, 95) if hover else GREEN), GREEN_EDGE
    else:
        face, edge = (GREY_HOVER if hover else GREY), BTN_EDGE
    body = rect.move(0, 2 if pressed else 0)
    pygame.draw.rect(screen, edge, rect.move(0, 3), border_radius=10)
    pygame.draw.rect(screen, tuple(max(0, c - 14) for c in face) if pressed else face, body, border_radius=10)
    if not pressed:  # a faint light line along the top edge gives the raised look
        pygame.draw.line(screen, tuple(min(255, c + 24) for c in face), (body.x + 10, body.y + 1),
                         (body.right - 10, body.y + 1))
    _text(screen, font, label, TEXT, body.center, center=True)


_SHADOWS: dict[tuple[int, int, int], pygame.Surface] = {}
_BACKDROPS: list[pygame.Surface] = []
_CHECK_GLOW: list[pygame.Surface] = []


def _check_glow() -> pygame.Surface:
    """Return a cached SQ x SQ smooth radial red glow for a king in check."""
    if not _CHECK_GLOW:
        surf = pygame.Surface((SQ, SQ), pygame.SRCALPHA)
        cx, cy = SQ // 2, SQ // 2
        max_r = SQ // 2
        for r in range(max_r, 0, -1):
            t = 1.0 - r / max_r
            alpha = int(240 * (t ** 0.75))
            pygame.draw.circle(surf, (235, 52, 46, alpha), (cx, cy), r)
        _CHECK_GLOW.append(surf)
    return _CHECK_GLOW[0]


def _shadow_surface(size: tuple[int, int], radius: int) -> pygame.Surface:
    """Return a soft drop shadow for a rounded rectangle of this size (SHADOW_PAD larger on every side)."""
    key = (size[0], size[1], radius)
    if key not in _SHADOWS:
        w, h = size
        surf = pygame.Surface((w + 2 * SHADOW_PAD, h + 2 * SHADOW_PAD), pygame.SRCALPHA)
        for grow in range(SHADOW_PAD, 0, -2):  # stacked translucent layers fall off smoothly
            pygame.draw.rect(surf, (0, 0, 0, 11), (SHADOW_PAD - grow, SHADOW_PAD - grow, w + 2 * grow, h + 2 * grow),
                             border_radius=radius + grow)
        _SHADOWS[key] = surf
    return _SHADOWS[key]


def _backdrop() -> pygame.Surface:
    """Return the page background: a slow vertical gradient from BG_TOP to BG_BOTTOM (built once)."""
    if not _BACKDROPS:
        surf = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            t = y / (HEIGHT - 1)
            pygame.draw.line(surf, tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)), (0, y), (WIDTH, y))
        _BACKDROPS.append(surf)
    return _BACKDROPS[0]


def _card(surface: pygame.Surface, rect: pygame.Rect, radius: int, fill: Rgb = PANEL, lift: int = 4) -> None:
    """Draw a card: a soft shadow, the fill and a 1 px border."""
    surface.blit(_shadow_surface(rect.size, radius), (rect.x - SHADOW_PAD, rect.y - SHADOW_PAD + lift))
    pygame.draw.rect(surface, fill, rect, border_radius=radius)
    pygame.draw.rect(surface, BORDER, rect, 1, border_radius=radius)


def _overline(screen: pygame.Surface, font: pygame.font.Font, text: str, colour: Rgb, pos: tuple[int, int]) -> None:
    """Draw a small upper-case section label with a little extra letter spacing."""
    x = pos[0]
    for ch in text.upper():
        glyph = font.render(ch, True, colour)
        screen.blit(glyph, (x, pos[1]))
        x += glyph.get_width() + 2


def _static_layer() -> pygame.Surface:
    """Return everything in the game window that never changes: backdrop, board frame, cards and dividers."""
    layer = _backdrop().copy()
    frame = pygame.Rect(BAR_X, BOARD_Y - FRAME, BAR_W, 8 * SQ + 2 * FRAME)
    _card(layer, frame, 16, FRAME_FILL, lift=6)
    board = pygame.Rect(BOARD_X, BOARD_Y, 8 * SQ, 8 * SQ)
    pygame.draw.rect(layer, (22, 21, 19), board.inflate(4, 4), border_radius=3)  # a dark groove around the squares
    for y in (TOP_Y, BOTTOM_Y):
        _card(layer, pygame.Rect(BAR_X, y, BAR_W, BAR_H), 10)
    _card(layer, MOVES_RECT, 12)
    _card(layer, STATUS_RECT, 12)
    pygame.draw.line(layer, BORDER, (MOVES_RECT.x + 16, MOVES_RECT.y + 44), (MOVES_RECT.right - 16, MOVES_RECT.y + 44))
    nav_line_y = MOVES_RECT.bottom - NAV_H
    pygame.draw.line(layer, BORDER, (MOVES_RECT.x + 16, nav_line_y), (MOVES_RECT.right - 16, nav_line_y))
    return layer


# ---- menu --------------------------------------------------------------------------------------------------
BACK: Final[int] = -1
NUMBER_KEYS: Final[tuple[int, ...]] = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)


def _menu_key(key: int, focus: int, count: int, back: bool) -> int | tuple[int] | None:
    """Return what a key does on a menu page with count cards.

    An int is a choice (a card index, or BACK); a one-item tuple is the new focus; None means the key does nothing.
    Up and Down (or W and S) move the focus, Enter or Space picks it, 1 to 4 pick a card, Backspace goes back.
    """
    if key in (pygame.K_UP, pygame.K_w):
        return ((focus - 1) % count,)
    if key in (pygame.K_DOWN, pygame.K_s, pygame.K_TAB):
        return ((focus + 1) % count,)
    if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
        return focus
    if key in NUMBER_KEYS[:count]:
        return NUMBER_KEYS.index(key)
    if key == pygame.K_BACKSPACE and back:
        return BACK
    if key == pygame.K_F11:
        _toggle_fullscreen()
    return None


def _menu_base(fonts: _Fonts, title: str, rects: list[pygame.Rect], options: list[tuple[str, str]]) -> pygame.Surface:
    """Draw the parts of a menu page that do not change while it is open: backdrop, logo, headings and cards."""
    base = _backdrop().copy()
    cx = WIDTH // 2
    for grow, alpha in ((26, 14), (17, 24), (8, 40)):  # a soft glow behind the logo badge
        glow = pygame.Surface((180, 180), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*GREEN, alpha), (90, 90), 42 + grow)
        base.blit(glow, (cx - 90, 104 - 90))
    pygame.draw.circle(base, GREEN_EDGE, (cx, 108), 44)
    pygame.draw.circle(base, GREEN, (cx, 105), 44)
    try:
        emblem = _png_piece("n", 62)
        base.blit(emblem, emblem.get_rect(center=(cx, 103)))
    except (pygame.error, OSError):
        _text(base, fonts.display, "♞" if fonts.has_glyphs else "C", (24, 44, 14), (cx, 104), center=True)
    _text(base, fonts.display, "Chess AI", TEXT, (cx, 196), center=True)
    _text(base, fonts.small, "Minimax with alpha-beta pruning", DIM, (cx, 240), center=True)
    _text(base, fonts.head, title, TEXT, (cx, 304), center=True)
    for n, (r, (label, note)) in enumerate(zip(rects, options), start=1):
        _card(base, r, 14, CARD_RAISED)
        badge = pygame.Rect(r.right - 52, r.centery - 14, 28, 28)   # the number key that picks this card
        pygame.draw.rect(base, (44, 43, 40), badge, border_radius=7)
        pygame.draw.rect(base, BORDER, badge, 1, border_radius=7)
        _text(base, fonts.label, str(n), DIM, badge.center, center=True)
        _text(base, fonts.bold, label, TEXT, (r.x + 32, r.y + 15))
        _text(base, fonts.small, note, DIM, (r.x + 32, r.y + 48), width=r.width - 96)
    _text(base, fonts.caption, "↑ ↓  choose    ·    Enter or 1-4  pick    ·    Backspace  back    ·    F11  full screen"
          "    ·    Esc  quit", MUTED, (cx, HEIGHT - 34), center=True)
    return base


def _choose(screen: pygame.Surface, clock: pygame.time.Clock, fonts: _Fonts, title: str,
            options: list[tuple[str, str]], back: bool) -> int | None:
    """Show one menu page of (label, description) cards.

    Returns the index of the clicked card, BACK for the back button, or None if the window was closed.
    """
    rects = [pygame.Rect(WIDTH // 2 - 250, 346 + i * 102, 500, 86) for i in range(len(options))]
    back_rect = pygame.Rect(28, 24, 120, 46)
    base = _menu_base(fonts, title, rects, options)
    focus = 0   # the card the keyboard points at (the mouse moves it too); Enter picks it
    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                return None
            if ev.type == pygame.KEYDOWN:
                picked = _menu_key(ev.key, focus, len(options), back)
                if isinstance(picked, tuple):
                    focus = picked[0]
                elif picked is not None:
                    return picked
            if ev.type == pygame.MOUSEMOTION:
                focus = next((i for i, r in enumerate(rects) if r.collidepoint(ev.pos)), focus)
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if back and back_rect.collidepoint(ev.pos):
                    return BACK
                for i, r in enumerate(rects):
                    if r.collidepoint(ev.pos):
                        return i
        screen.blit(base, (0, 0))
        mouse = pygame.mouse.get_pos()
        for i, (r, (label, note)) in enumerate(zip(rects, options)):
            if i == focus:  # focus (keyboard or mouse): a lighter card, a green stripe and an arrow
                pygame.draw.rect(screen, GREY_HOVER, r, border_radius=14)
                pygame.draw.rect(screen, GREEN, r, 1, border_radius=14)
                pygame.draw.rect(screen, GREEN, (r.x + 10, r.y + 16, 5, r.height - 32), border_radius=2)
                _text(screen, fonts.bold, label, TEXT, (r.x + 32, r.y + 15))
                _text(screen, fonts.small, note, TEXT, (r.x + 32, r.y + 48), width=r.width - 96)
                pygame.draw.lines(screen, GREEN, False, [(r.right - 40, r.centery - 10), (r.right - 28, r.centery),
                                                         (r.right - 40, r.centery + 10)], 3)
        if back:
            _button(screen, fonts.bold, back_rect, "< Back")
        pygame.display.flip()
        _set_cursor(any(r.collidepoint(mouse) for r in rects) or (back and back_rect.collidepoint(mouse)))
        clock.tick(FPS)


LEVEL_CARDS: Final[list[tuple[str, str]]] = [
    ("Easy", "Depth up to 2, up to 0.5 s, sometimes a slightly weaker move"),
    ("Medium", "Depth up to 3, up to 1 s"),
    ("Hard", "Depth up to 5, up to 2 s")]
MODE_CARDS: Final[list[tuple[str, str]]] = [
    ("Human vs AI", "You play against the computer"),
    ("AI vs AI", "Watch two computer players"),
    ("Human vs Human", "Two players on one screen"),
    ("AI vs Stockfish", "Watch our AI play Stockfish live")]
STOCKFISH_ELOS: Final[tuple[int, ...]] = (MIN_ELO, 1500, 1800, 2200)
ELO_CARDS: Final[list[tuple[str, str]]] = [
    (f"Elo {MIN_ELO}", "Weakest setting, used for the report's rating"),
    ("Elo 1500", "Club player"),
    ("Elo 1800", "Strong club player"),
    ("Elo 2200", "Expert")]
SIDE_CARDS: Final[list[tuple[str, str]]] = [("White", "Our AI moves first"), ("Black", "Stockfish moves first")]


class MenuChoice(tuple[Mode, Level, Level, Color]):
    """(mode, White's level, Black's level, colour) as a plain 4-tuple, plus the Stockfish Elo as .elo."""

    elo: int

    def __new__(cls, mode: Mode, white_level: Level, black_level: Level, color: Color,
                elo: int = DEFAULT_ELO) -> MenuChoice:
        """Make the 4-tuple and attach elo (only AI vs Stockfish uses it)."""
        choice = super().__new__(cls, (mode, white_level, black_level, color))
        choice.elo = elo
        return choice


def _menu(screen: pygame.Surface, clock: pygame.time.Clock, fonts: _Fonts) -> MenuChoice | None:
    """Ask for the mode, the level(s), the Stockfish Elo and the colour (only the pages that apply).

    Returns (mode, White's level, Black's level, colour) with .elo, or None if the window was closed. In Human vs AI
    both levels are the AI's level and the colour is the human's; in AI vs Stockfish both levels are our AI's level
    and the colour is the side our AI plays.
    """
    mode, white_level, black_level, color, elo = Mode.HUMAN_VS_AI, EASY, EASY, WHITE, DEFAULT_ELO
    levels = (EASY, MEDIUM, HARD)
    page = "mode"
    while True:
        if page == "mode":
            i = _choose(screen, clock, fonts, "Choose a mode", MODE_CARDS, back=False)
            if i is None:
                return None
            mode = Mode(i + 1)
            page = "level" if mode is not Mode.HUMAN_VS_HUMAN else "done"
        elif page in ("level", "black"):
            title = "Choose a level"
            if mode is Mode.AI_VS_AI:
                title = "White's level" if page == "level" else "Black's level"
            elif mode is Mode.AI_VS_STOCKFISH:
                title = "Our AI's level"
            i = _choose(screen, clock, fonts, title, LEVEL_CARDS, back=True)
            if i is None:
                return None
            if i == BACK:
                page = "mode" if page == "level" else "level"
                continue
            if page == "level":
                white_level = black_level = levels[i]
                page = {Mode.AI_VS_AI: "black", Mode.HUMAN_VS_AI: "color", Mode.AI_VS_STOCKFISH: "elo"}.get(mode, "done")
            else:
                black_level = levels[i]
                page = "done"
        elif page == "elo":
            i = _choose(screen, clock, fonts, "Stockfish's strength", ELO_CARDS, back=True)
            if i is None:
                return None
            if i == BACK:
                page = "level"
                continue
            elo = STOCKFISH_ELOS[i]
            page = "side"
        elif page == "side":
            i = _choose(screen, clock, fonts, "Our AI plays", SIDE_CARDS, back=True)
            if i is None:
                return None
            if i == BACK:
                page = "elo"
                continue
            color = WHITE if i == 0 else BLACK
            page = "done"
        elif page == "color":
            i = _choose(screen, clock, fonts, "Play as", [
                ("White", "You move first"), ("Black", "The computer moves first")], back=True)
            if i is None:
                return None
            if i == BACK:
                page = "level"
                continue
            color = WHITE if i == 0 else BLACK
            page = "done"
        else:
            return MenuChoice(mode, white_level, black_level, color, elo)


def _wrap(font: pygame.font.Font, text: str, width: int) -> list[str]:
    """Return text broken into lines at spaces so that each line fits width pixels."""
    lines: list[str] = []
    line = ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if line and font.size(trial)[0] > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + ([line] if line else [])


NOTICE: Final[pygame.Rect] = pygame.Rect(WIDTH // 2 - 330, 262, 660, 440)
NOTICE_BACK: Final[pygame.Rect] = pygame.Rect(NOTICE.centerx - 120, NOTICE.bottom - 78, 240, 52)


def _notice(screen: pygame.Surface, clock: pygame.time.Clock, fonts: _Fonts, title: str, lines: list[str]) -> bool:
    """Show a card with a red top edge, a title, wrapped lines and a Back to menu button.

    Returns True for Back to menu (click, Enter, Space or Backspace), False if the window was closed (or Esc).
    """
    base = _backdrop().copy()
    cx = WIDTH // 2
    pygame.draw.circle(base, (130, 38, 36), (cx, 108), 44)
    pygame.draw.circle(base, RED, (cx, 105), 44)
    _text(base, fonts.display, "!", TEXT, (cx, 104), center=True)
    _text(base, fonts.display, "Chess AI", TEXT, (cx, 196), center=True)
    _card(base, NOTICE, 16)
    pygame.draw.rect(base, RED, (NOTICE.x, NOTICE.y, NOTICE.width, 10), border_top_left_radius=16,
                     border_top_right_radius=16)
    _text(base, fonts.head, title, TEXT, (cx, NOTICE.y + 48), center=True)
    y = NOTICE.y + 88
    for k, paragraph in enumerate(lines):
        for line in _wrap(fonts.small, paragraph, NOTICE.width - 64):
            _text(base, fonts.small, line, DIM if k else TEXT, (NOTICE.x + 32, y))
            y += 25
        y += 10
    _text(base, fonts.caption, "Enter  back to the menu    ·    Esc  quit", MUTED, (cx, HEIGHT - 34), center=True)
    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                return False
            if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
                                                        pygame.K_BACKSPACE):
                return True
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and NOTICE_BACK.collidepoint(ev.pos):
                return True
        screen.blit(base, (0, 0))
        _button(screen, fonts.bold, NOTICE_BACK, "Back to menu", primary=True)
        pygame.display.flip()
        _set_cursor(NOTICE_BACK.collidepoint(pygame.mouse.get_pos()))
        clock.tick(FPS)


def stockfish_notice(err: StockfishError) -> tuple[str, list[str]]:
    """Return the title and the lines of the card shown when Stockfish cannot be used."""
    if isinstance(err, StockfishNotExecutableError):
        title = "Stockfish could not be run"
    elif isinstance(err, StockfishNotFoundError):
        title = "Stockfish wasn't found"
    else:
        title = "Stockfish could not be started"
    return title, [str(err).replace(INSTALL_HINT, "").strip(),
                   "AI vs Stockfish needs Stockfish installed separately (it is not part of this project). "
                   "Install it, for example: apt install stockfish, brew install stockfish, or download it from "
                   "stockfishchess.org.",
                   f"If it is installed but not on the PATH, set {ENV_VAR} to the executable before starting, "
                   f"for example: {ENV_VAR}=/usr/games/stockfish python main.py --gui"]


# ---- notation -------------------------------------------------------------------------------------------------
def _slides(board: tuple[str, ...], move: Move) -> list[tuple[int, int, str]]:
    """Return the (from, to, piece) slides a move causes: the piece itself, plus the rook when castling."""
    slides = [(move.from_sq, move.to_sq, board[move.from_sq])]
    if move.flag is MoveFlag.CASTLE_KING:
        slides.append((move.to_sq + 1, move.to_sq - 1, board[move.to_sq + 1]))
    elif move.flag is MoveFlag.CASTLE_QUEEN:
        slides.append((move.to_sq - 2, move.to_sq + 1, board[move.to_sq - 2]))
    return slides


FIGURINES: Final[dict[str, str]] = dict(zip("KQRBN", "♚♛♜♝♞"))   # solid glyphs, drawn in the text colour


def figurine(text: str) -> str:
    """Return a SAN move with its piece letters drawn as chess figurines, for example "Nf3" -> "♘f3", "e8=Q" -> "e8=♕"."""
    if text.startswith("O-O"):
        return text
    if text[:1] in FIGURINES:
        text = FIGURINES[text[0]] + text[1:]
    if "=" in text:
        head, tail = text.split("=", 1)
        text = head + "=" + FIGURINES.get(tail[:1], tail[:1]) + tail[1:]
    return text


def san(game: ChessGame, before: State, move: Move, after: State) -> str:
    """Return a move in standard algebraic notation (for example Nf3, exd5, O-O, e8=Q+), asking only ChessGame."""
    if move.flag is MoveFlag.CASTLE_KING:
        text = "O-O"
    elif move.flag is MoveFlag.CASTLE_QUEEN:
        text = "O-O-O"
    else:
        piece = before.board[move.from_sq]
        kind = piece.upper()
        capture = move.flag in (MoveFlag.CAPTURE, MoveFlag.EN_PASSANT, MoveFlag.PROMOTION_CAPTURE)
        target = FILES[move.to_sq % 8] + str(move.to_sq // 8 + 1)
        if kind == "P":
            text = (FILES[move.from_sq % 8] + "x" if capture else "") + target
        else:
            rivals = [m for m in game.actions(before)
                      if m.to_sq == move.to_sq and m.from_sq != move.from_sq and before.board[m.from_sq] == piece]
            tag = ""
            if rivals:
                if all(m.from_sq % 8 != move.from_sq % 8 for m in rivals):
                    tag = FILES[move.from_sq % 8]
                elif all(m.from_sq // 8 != move.from_sq // 8 for m in rivals):
                    tag = str(move.from_sq // 8 + 1)
                else:
                    tag = FILES[move.from_sq % 8] + str(move.from_sq // 8 + 1)
            text = kind + tag + ("x" if capture else "") + target
        if move.promotion is not None:
            text += "=" + move.promotion.upper()
    outcome = game.outcome(after)
    if outcome is not None and outcome.reason == "checkmate":
        return text + "#"
    return text + ("+" if game.in_check(after) else "")


# ---- premoves ---------------------------------------------------------------------------------------------------
_KNIGHT_STEPS: Final[tuple[tuple[int, int], ...]] = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
_KING_STEPS: Final[tuple[tuple[int, int], ...]] = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))


def premove_targets(board: tuple[str, ...], sq: int) -> set[int]:
    """Return the squares a premove of the piece on sq may aim at: where its pattern reaches on an otherwise empty board.

    This only decides what the GUI offers while the opponent thinks (lichess does the same). Whether the premove is
    played is decided later by game.actions, once it is really this side's turn.
    """
    piece = board[sq]
    if piece == EMPTY:
        return set()
    kind, white = piece.lower(), piece.isupper()
    f, r = sq % 8, sq // 8
    out: set[int] = set()

    def add(df: int, dr: int) -> bool:
        nf, nr = f + df, r + dr
        if 0 <= nf < 8 and 0 <= nr < 8:
            out.add(nr * 8 + nf)
            return True
        return False

    if kind == "n":
        for df, dr in _KNIGHT_STEPS:
            add(df, dr)
    elif kind == "k":
        for df, dr in _KING_STEPS:
            add(df, dr)
        if f == 4 and r == (0 if white else 7):   # castling squares from the starting square
            add(2, 0)
            add(-2, 0)
    elif kind == "p":
        step = 1 if white else -1
        add(0, step)
        add(-1, step)
        add(1, step)
        if r == (1 if white else 6):
            add(0, 2 * step)
    else:
        rays = {"r": _KING_STEPS[0::2], "b": _KING_STEPS[1::2], "q": _KING_STEPS}[kind]
        for df, dr in rays:
            k = 1
            while add(df * k, dr * k):
                k += 1
    return out


# ---- what the main thread knows about the game ------------------------------------------------------------------
@dataclass
class _Prefs:
    """Settings that last for the whole run of the window."""
    theme: int = 0          # index into THEMES
    rematch: bool = False   # set when the game ended with Rematch: the next game skips the menu
    pieces: int = 0         # index into PIECE_STYLES
    stockfish_elo: int = DEFAULT_ELO   # the last Elo picked for AI vs Stockfish (a rematch keeps it)


def rematch_choice(choice: tuple[Mode, Level, Level, Color]) -> tuple[Mode, Level, Level, Color]:
    """Return the settings of a rematch: the same mode, with the sides switched (the human's colour and the levels)."""
    mode, white_level, black_level, color = choice
    return mode, black_level, white_level, (BLACK if color is WHITE else WHITE)


class _Pace:
    """AI vs AI pacing shared by the window and the worker thread: a pause switch and a delay between moves."""

    def __init__(self, delay: float = 0.5) -> None:
        """Start running, with the given delay in seconds between moves."""
        self.delay = delay
        self.paused = False
        self.blocked = False   # True while the worker thread is waiting here, so the AI is not thinking
        self.step_once = False  # while paused: let exactly one more move through

    def toggle_pause(self) -> None:
        """Pause, or resume; a move already being searched still finishes."""
        self.paused = not self.paused

    def cycle_delay(self) -> None:
        """Switch to the next delay in DELAYS (0, 0.5, 1 s, then 0 again)."""
        nxt = (DELAYS.index(self.delay) + 1) % len(DELAYS) if self.delay in DELAYS else 0
        self.delay = DELAYS[nxt]

    def step(self) -> None:
        """While paused, let the next move be played; the game stays paused after it."""
        if self.paused:
            self.step_once = True

    def wait(self, stop: threading.Event | None) -> None:
        """Called by the worker thread after each move: sleep the delay, then wait while paused. Ends early on stop.

        A step (while paused) ends the wait at once, so the next move is searched and played.
        """
        self.blocked = True
        try:
            end = time.monotonic() + self.delay
            while stop is None or not stop.is_set():
                if self.paused and self.step_once:
                    self.step_once = False
                    return
                if time.monotonic() < end or self.paused:
                    time.sleep(0.02)
                else:
                    return
        finally:
            self.blocked = False


@dataclass
class _Drag:
    """A piece that is being dragged with the mouse."""
    sq: int
    origin: tuple[int, int]
    pos: tuple[int, int]
    was_selected: bool
    premove: bool = False      # dragging to set a premove while the opponent thinks
    moved: bool = False


@dataclass
class _Board:
    """The latest state, the move list, the player's selection and the animations."""
    game: ChessGame
    flip: bool
    verbose: bool
    names: tuple[str, str]                      # (White's name, Black's name)
    human: Color | None                         # the human's colour in Human vs AI, else None
    cap: float                                  # the AI's time cap in seconds (for the think bar)
    state: State
    states: list[State] = field(default_factory=list)
    moves: list[str] = field(default_factory=list)
    last_move: Move | None = None
    outcome: Outcome | None = None
    outcome_t: float = 0.0
    modal_open: bool = True
    info: str = ""
    stats: str = ""
    message: str = ""
    selected: int | None = None
    pending: tuple[int, int] | None = None      # a pawn move waiting for its promotion piece
    drag: _Drag | None = None
    resign_until: float = 0.0                   # a second click on Resign before this time resigns
    think_t0: float = 0.0
    legal: list[Move] = field(default_factory=list)
    move_objs: list[Move] = field(default_factory=list)   # move_objs[i] led from states[i] to states[i + 1]
    view: int | None = None                     # index of the state on show while reviewing; None means live
    prefs: _Prefs = field(default_factory=_Prefs)
    sounds: list[str] = field(default_factory=list)
    anim: tuple[list[tuple[int, int, str]], float] | None = None   # (slides, start time)
    captured: dict[Color, list[str]] = field(default_factory=lambda: {WHITE: [], BLACK: []})
    lead: int = 0                               # material points White is ahead (negative: Black is ahead)
    caps: dict[Color, float] = field(default_factory=dict)   # each AI side's time cap, for its think bar
    pace: _Pace | None = None                   # set in AI vs AI only
    evals: list[int | None] = field(default_factory=list)   # evals[i]: the AI's score of states[i], White's view
    next_eval: int | None = None                # the score of the search whose move has not arrived yet
    eval_share: float = 0.5                     # White's share of the evaluation bar as drawn (eases to the target)
    eval_on: bool = True                        # draw the evaluation bar (level until an AI or a hint scores)
    marks: set[int] = field(default_factory=set)            # right-clicked squares
    arrows: dict[tuple[int, int], str] = field(default_factory=dict)   # (from, to) -> colour name of the arrow
    right_from: int | None = None               # the square a right-button press started on
    help_open: bool = False                     # the shortcuts card (H) is on screen
    hint_busy: bool = False                     # a hint search is running
    flash: tuple[int, float] | None = None      # (square, start time) of the red flash after an illegal try
    pre_selected: int | None = None             # the piece picked up for a premove while the AI thinks
    premove: tuple[int, int] | None = None      # (from, to) to play as soon as it is the human's turn, if legal
    stockfish: Color | None = None              # the side Stockfish plays in AI vs Stockfish, else None
    failure: str = ""                           # why an external engine stopped mid-game (the game cannot go on)
    clocks: dict[Color, float] = field(default_factory=lambda: {WHITE: 0.0, BLACK: 0.0})
    clock_history: list[tuple[float, float]] = field(default_factory=list)   # (white_s, black_s) at each state
    clock_t0: float = 0.0                       # monotonic timestamp when the current turn started

    def targets(self) -> list[Move]:
        """Return the legal moves of the selected piece."""
        return [m for m in self.legal if m.from_sq == self.selected]

    def apply(self, event: tuple) -> None:  # type: ignore[type-arg]
        """Take one event from the worker thread into the display state."""
        kind = event[0]
        if kind == "state":
            self._new_state(event[1], event[2])
        elif kind == "message":
            self.message = event[1]
        elif kind == "search":
            name, result = event[1], event[2]
            move = "-"
            if result.move is not None:   # the search arrives before its move, so self.state is still the position before
                move = san(self.game, self.state, result.move, self.game.result(self.state, result.move))
            self.info = f"{name} played {move}"
            self.stats = f"depth {result.depth}, {result.nodes:,} nodes, {result.elapsed:.1f} s" if self.verbose else ""
            # the search runs before its move arrives, so the side that searched is still the side to move
            self.next_eval = result.score if self.state.turn is WHITE else -result.score
        elif kind == "hint":   # a hint search finished: show it only if the position has not changed since
            state, result = event[1], event[2]
            self.hint_busy = False
            if state is self.state and result.move is not None:
                self.arrows[(result.move.from_sq, result.move.to_sq)] = "green"
                self.evals[-1] = result.score if state.turn is WHITE else -result.score   # the bar shows it too
                after = self.game.result(state, result.move)
                self.message = f"Hint: {san(self.game, state, result.move, after)}  (depth {result.depth})"
        elif kind == "outcome":
            now = time.monotonic()
            if self.clock_t0 > 0.0 and self.outcome is None and not (self.pace is not None and self.pace.paused):
                self.clocks[self.state.turn] += max(0.0, now - self.clock_t0)
            self.outcome, self.outcome_t, self.modal_open = event[1], now, True
            self.sounds = [end_sound(event[1], self.human)]  # replaces the move sound of the last move
        elif kind == "failed":   # the worker thread lost Stockfish; the board stays for review
            self.failure = event[1]
            self.message = "New game goes back to the menu"
            self.sounds.append("illegal")

    def _new_state(self, new: State, move: Move | None) -> None:
        """Record a new position: a move was played, or the session went back (undo)."""
        now = time.monotonic()
        undone = new in self.states
        if undone:
            idx = self.states.index(new)
            del self.states[idx + 1:]
            del self.moves[idx:]
            del self.move_objs[idx:]
            del self.evals[idx + 1:]
            del self.clock_history[idx + 1:]
            if self.clock_history:
                w_s, b_s = self.clock_history[-1]
                self.clocks = {WHITE: w_s, BLACK: b_s}
            self.anim = None
            self.outcome = None
            self.sounds.append("undo")
            self.premove = None
        else:
            if move is not None:
                if self.clock_t0 > 0.0:
                    self.clocks[self.state.turn] += max(0.0, now - self.clock_t0)
                self.moves.append(san(self.game, self.state, move, new))
                self.move_objs.append(move)
                self.anim = (_slides(self.state.board, move), now)
            self.states.append(new)
            self.evals.append(self.next_eval)
            self.clock_history.append((self.clocks[WHITE], self.clocks[BLACK]))
            if len(self.states) > 1:  # the starting position itself makes no sound
                self.sounds.append(sound_for(self.game, new, move))
        self.next_eval = None
        self.clear_annotations()
        self.state, self.last_move = new, (move if not undone else None)
        self.legal = self.game.actions(new)
        self.selected = self.pending = self.drag = self.pre_selected = None
        self.view = None  # a new position snaps back to the live game
        self.message = ""
        self.think_t0 = now
        self.clock_t0 = now
        self._count_material()

    def clock_seconds(self, side: Color, now: float | None = None) -> float:
        """Return the elapsed thinking time in seconds for side (live tick while it is their active turn)."""
        if self.view is not None and self.view < len(self.clock_history):
            w_s, b_s = self.clock_history[self.view]
            return w_s if side is WHITE else b_s
        base = self.clocks[side]
        paused = self.pace is not None and self.pace.paused
        if self.outcome is None and not self.failure and not paused and self.state.turn is side and self.clock_t0 > 0.0:
            t = time.monotonic() if now is None else now
            return base + max(0.0, t - self.clock_t0)
        return base

    def _count_material(self) -> None:
        """Work out which pieces each side has captured and who leads in material points."""
        present = {p: 0 for p in WHITE_PIECES + BLACK_PIECES}
        for p in self.shown().board:
            if p != EMPTY:
                present[p] += 1
        self.captured = {WHITE: [], BLACK: []}
        lead = 0
        for kind, white_p, black_p in zip(PIECE_ORDER, WHITE_PIECES, BLACK_PIECES):
            lead += POINTS[kind] * (present[white_p] - present[black_p])
            self.captured[WHITE] += [black_p] * max(0, START_COUNTS[kind] - present[black_p])
            self.captured[BLACK] += [white_p] * max(0, START_COUNTS[kind] - present[white_p])
        for side in (WHITE, BLACK):
            self.captured[side] = sorted((p for p in self.captured[side] if p.lower() != "k"),
                                         key=lambda p: -POINTS[p.lower()])
        self.lead = lead

    def square_at(self, pos: tuple[int, int]) -> int | None:
        """Return the square under a pixel position, or None if it is outside the board."""
        x, y = pos[0] - BOARD_X, pos[1] - BOARD_Y
        if not (0 <= x < 8 * SQ and 0 <= y < 8 * SQ):
            return None
        col, row = x // SQ, y // SQ
        file, rank = (7 - col, row) if self.flip else (col, 7 - row)
        return rank * 8 + file

    def square_rect(self, sq: int) -> pygame.Rect:
        """Return the pixel rectangle of a square."""
        file, rank = sq % 8, sq // 8
        col, row = (7 - file, rank) if self.flip else (file, 7 - rank)
        return pygame.Rect(BOARD_X + col * SQ, BOARD_Y + row * SQ, SQ, SQ)

    def promotion_choices(self) -> list[tuple[str, pygame.Rect]]:
        """Return the four promotion pieces with their rectangles, stacked from the destination square inward."""
        if self.pending is None:
            return []
        dst = self.square_rect(self.pending[1])
        step = SQ if dst.y == BOARD_Y else -SQ
        return [(p, pygame.Rect(dst.x, dst.y + i * step, SQ, SQ)) for i, p in enumerate(PROMOTION_ORDER)]

    def shown(self) -> State:
        """Return the position on show: the live one, or an earlier one while reviewing."""
        return self.state if self.view is None else self.states[self.view]

    def shown_last(self) -> Move | None:
        """Return the move that led to the position on show."""
        if self.view is None:
            return self.last_move
        return self.move_objs[self.view - 1] if self.view > 0 else None

    def set_view(self, index: int | None) -> None:
        """Show the position after index moves; None, or the last position, goes back to the live game."""
        if index is not None and index >= len(self.states) - 1:
            index = None
        self.view = None if index is None else max(0, index)
        self.selected = self.pending = self.drag = self.anim = None
        self._count_material()

    def annotate(self, start: int | None, end: int | None, colour: str = "orange") -> None:
        """Finish a right-button gesture: on one square it toggles a mark, across two squares it toggles an arrow."""
        if start is None or end is None:
            return
        if start == end:
            self.marks.symmetric_difference_update({start})
        elif self.arrows.get((start, end)) == colour:
            del self.arrows[(start, end)]
        else:
            self.arrows[(start, end)] = colour

    def flash_illegal(self, sq: int | None) -> None:
        """Flash a square red after an illegal try: the king when it is in check (the usual reason), else sq."""
        if self.game.in_check(self.state):
            sq = self.state.king_squares[self.state.turn]
        if sq is not None:
            self.flash = (sq, time.monotonic())

    def can_premove(self, waiting: bool) -> bool:
        """Return True while a premove may be set: Human vs AI, the AI thinking, the live game on show."""
        return self.human is not None and not waiting and self.outcome is None and self.view is None

    def premove_click(self, sq: int | None) -> None:
        """Handle a click while the AI thinks: pick up one of the human's pieces, set its premove, or cancel."""
        own = WHITE_PIECES if self.human is WHITE else BLACK_PIECES
        if sq is not None and self.pre_selected is not None and sq != self.pre_selected and \
                sq in premove_targets(self.state.board, self.pre_selected):
            self.premove, self.pre_selected = (self.pre_selected, sq), None
        elif sq is not None and self.state.board[sq] in own and sq != self.pre_selected:
            self.pre_selected, self.premove = sq, None
        else:
            self.pre_selected = self.premove = None   # a click anywhere else cancels

    def take_premove(self) -> Move | None:
        """Called when the human is to move: return the premove if it is legal now (a promotion makes a queen).

        The premove is used up either way; an illegal one is dropped silently, as on lichess.
        """
        pm, self.premove = self.premove, None
        if pm is None:
            return None
        moves = [m for m in self.legal if (m.from_sq, m.to_sq) == pm]
        return next((m for m in moves if m.promotion in (None, "q", "Q")), None)

    def clear_annotations(self) -> None:
        """Remove every mark and arrow (a left click on the board, or a new position)."""
        self.marks.clear()
        self.arrows.clear()
        self.right_from = None

    def shown_eval(self) -> int | None:
        """Return the newest AI score at or before the position on show (White's view), or None if there is none."""
        index = len(self.states) - 1 if self.view is None else self.view
        for score in reversed(self.evals[:index + 1]):
            if score is not None:
                return score
        return None

    def step(self, delta: int) -> None:
        """Move the review one position back (-1) or forward (+1)."""
        self.set_view((len(self.states) - 1 if self.view is None else self.view) + delta)

    def thinking(self, waiting: bool) -> bool:
        """Return True while the engine is choosing a move."""
        return not waiting and self.outcome is None and not self.failure and \
            not (self.pace is not None and self.pace.blocked)

    def thinker(self) -> str:
        """Return who is choosing the move now: "Stockfish" on Stockfish's turn, else "AI"."""
        return "Stockfish" if self.stockfish is not None and self.state.turn is self.stockfish else "AI"

    def modal_visible(self) -> bool:
        """Return True once the game-over card should show (a short pause lets the last move finish sliding)."""
        return self.outcome is not None and self.modal_open and time.monotonic() - self.outcome_t > 0.8

    def result_text(self) -> tuple[str, str]:
        """Return the headline and the reason of a finished game, for example ("You won", "by checkmate")."""
        o = self.outcome
        if o is None:
            return "", ""
        if o.winner is None:
            return "Draw", {"stalemate": "by stalemate", "fifty-move": "by the fifty-move rule",
                            "threefold": "by threefold repetition",
                            "insufficient-material": "by insufficient material"}.get(o.reason, "")
        reason = {"checkmate": "by checkmate", "resign": "by resignation"}.get(o.reason, o.reason)
        if self.human is not None:
            return ("You won" if o.winner == self.human else "You lost"), reason
        if self.stockfish is not None:
            return ("Stockfish won" if o.winner == self.stockfish else "Our AI won"), reason
        return f"{'White' if o.winner is WHITE else 'Black'} won", reason


def format_clock(seconds: float) -> str:
    """Return elapsed seconds formatted as M:SS (or H:MM:SS once an hour has passed)."""
    total = max(0, int(seconds))
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def export_fen(b: _Board) -> str:
    """Return the 6-field FEN of the position currently on show (live or reviewed)."""
    return to_fen(b.shown())


def format_pgn(b: _Board) -> str:
    """Return a clean PGN string for the game's move list and result."""
    if b.outcome is None:
        result = "*"
    elif b.outcome.winner is WHITE:
        result = "1-0"
    elif b.outcome.winner is BLACK:
        result = "0-1"
    else:
        result = "1/2-1/2"
    headers = [
        '[Event "Minimax Chess"]',
        f'[White "{b.names[0]}"]',
        f'[Black "{b.names[1]}"]',
        f'[Result "{result}"]',
    ]
    tokens: list[str] = []
    for i in range(0, len(b.moves), 2):
        pair = f"{i // 2 + 1}. {b.moves[i]}"
        if i + 1 < len(b.moves):
            pair += f" {b.moves[i + 1]}"
        tokens.append(pair)
    tokens.append(result)
    return "\n".join(headers) + "\n\n" + " ".join(tokens)


def _copy_text(text: str) -> bool:
    """Put text on the system clipboard through pygame.scrap if available; return True on success."""
    try:
        if not pygame.scrap.get_init():
            pygame.scrap.init()
        pygame.scrap.put(pygame.SCRAP_TEXT, text.encode("utf-8"))
        return True
    except pygame.error:
        return False


def _draw_king_badges(screen: pygame.Surface, b: _Board, fonts: _Fonts) -> None:
    """Draw compact Chess.com-style result badges on the kings after a finished game (when not under the modal)."""
    if b.outcome is None or b.modal_visible():
        return
    if b.view is not None and b.view < len(b.states) - 1:
        return
    shown = b.shown()
    r = 12

    def badge(sq: int, fill: Rgb, symbol: str) -> None:
        rect = b.square_rect(sq)
        cx, cy = rect.right - r - 2, rect.top + r + 2
        pygame.draw.circle(screen, (25, 25, 25), (cx, cy + 1), r + 1)
        pygame.draw.circle(screen, fill, (cx, cy), r)
        pygame.draw.circle(screen, (255, 255, 255), (cx, cy), r, 2)
        _text(screen, fonts.label, symbol, TEXT, (cx, cy), center=True)

    winner = b.outcome.winner
    if winner is None:
        for side in (WHITE, BLACK):
            badge(shown.king_squares[side], (110, 108, 104), "½")
    else:
        loser = BLACK if winner is WHITE else WHITE
        badge(shown.king_squares[winner], GREEN, "★")
        badge(shown.king_squares[loser], RED, "#" if b.outcome.reason == "checkmate" else "×")


def _overlay(screen: pygame.Surface, rect: pygame.Rect, colour: tuple[int, int, int, int]) -> None:
    """Blend a translucent colour over a rectangle."""
    layer = pygame.Surface(rect.size, pygame.SRCALPHA)
    layer.fill(colour)
    screen.blit(layer, rect.topleft)


def _toggle_fullscreen() -> None:
    """Switch between a window and full screen (F11); do nothing where the platform cannot."""
    try:
        pygame.display.toggle_fullscreen()
    except pygame.error:
        pass


def _set_cursor(hand: bool) -> None:
    """Show a hand cursor over things that can be clicked, the arrow otherwise."""
    try:
        pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if hand else pygame.SYSTEM_CURSOR_ARROW)
    except pygame.error:
        pass


def _draw_board(screen: pygame.Surface, b: _Board, fonts: _Fonts, big: dict[str, pygame.Surface],
                waiting: bool) -> None:
    """Draw the squares, highlights, coordinates, pieces, move hints, sliding and dragged pieces, the promotion picker."""
    now = time.monotonic()
    hover = b.square_at(pygame.mouse.get_pos())
    shown, last = b.shown(), b.shown_last()
    _, bright, dusk = THEMES[b.prefs.theme]
    in_check = b.game.in_check(shown)
    king_sq = shown.king_squares[shown.turn]
    target_sqs = {m.to_sq for m in b.targets()}
    for sq in range(64):
        rect = b.square_rect(sq)
        light = (sq % 8 + sq // 8) % 2 == 1
        pygame.draw.rect(screen, bright if light else dusk, rect)
        if last is not None and sq in (last.from_sq, last.to_sq):
            _overlay(screen, rect, LAST_TINT)
            if sq == last.to_sq:
                pygame.draw.rect(screen, LAST_EDGE, rect, 2)
        if sq == b.selected:
            _overlay(screen, rect, (255, 255, 51, 165))
        if sq == hover and sq in target_sqs and waiting and b.view is None:
            _overlay(screen, rect, (255, 255, 255, 65))
        if sq in b.marks:
            _overlay(screen, rect, MARK_RED)
        if b.premove is not None and sq in b.premove:
            _overlay(screen, rect, PREMOVE_TINT)
        if sq == b.pre_selected:
            _overlay(screen, rect, (*PREMOVE_TINT[:3], 150))
        if b.flash is not None and b.flash[0] == sq and now - b.flash[1] < FLASH_SECONDS:
            fade = 1 - (now - b.flash[1]) / FLASH_SECONDS   # strong at once, then fading out
            _overlay(screen, rect, (*RED, int(210 * fade ** 0.7)))
        if in_check and sq == king_sq and not b.modal_visible():  # smooth radial glow under the checked king
            screen.blit(_check_glow(), rect.topleft)
        file, rank = sq % 8, sq // 8
        edge = 7 if b.flip else 0
        ink = dusk if light else bright
        if file == edge:
            _text(screen, fonts.coord, str(rank + 1), ink, (rect.x + 7, rect.y + 5))
        if rank == edge:
            label = fonts.coord.render(FILES[file], True, ink)
            screen.blit(label, (rect.right - label.get_width() - 7, rect.bottom - label.get_height() - 5))
    if hover is not None and b.outcome is None and b.view is None and (waiting or b.drag is not None):
        pygame.draw.rect(screen, (255, 255, 255), b.square_rect(hover), 3)
    slides = b.anim[0] if b.anim is not None else []
    if b.anim is not None and now - b.anim[1] >= SLIDE_SECONDS:
        slides, b.anim = [], None
    hidden = {dst for _, dst, _ in slides}
    if b.drag is not None:
        hidden.add(b.drag.sq)
    for sq in range(64):
        piece = shown.board[sq]
        if piece != EMPTY and sq not in hidden:
            surf = big[piece]
            screen.blit(surf, surf.get_rect(center=b.square_rect(sq).center))
    if b.pre_selected is not None:   # premove targets: hollow blue-grey dots
        for t in premove_targets(b.state.board, b.pre_selected):
            rect = b.square_rect(t)
            layer = pygame.Surface(rect.size, pygame.SRCALPHA)
            pygame.draw.circle(layer, (*PREMOVE_TINT[:3], 140), (SQ // 2, SQ // 2), SQ // 7)
            screen.blit(layer, rect.topleft)
    for m in b.targets():
        rect = b.square_rect(m.to_sq)
        layer = pygame.Surface(rect.size, pygame.SRCALPHA)
        if b.state.board[m.to_sq] != EMPTY or m.flag is MoveFlag.EN_PASSANT:
            pygame.draw.circle(layer, (0, 0, 0, 58), (SQ // 2, SQ // 2), SQ // 2 - 3, 7)
        else:
            pygame.draw.circle(layer, (0, 0, 0, 55), (SQ // 2, SQ // 2), SQ // 7)
        screen.blit(layer, rect.topleft)
    if b.anim is not None:
        p = min(1.0, (now - b.anim[1]) / SLIDE_SECONDS)
        p = 1 - (1 - p) ** 2  # ease out
        for src, dst, piece in slides:
            a, c = b.square_rect(src).center, b.square_rect(dst).center
            surf = big[piece]
            screen.blit(surf, surf.get_rect(center=(a[0] + (c[0] - a[0]) * p, a[1] + (c[1] - a[1]) * p)))
    _draw_king_badges(screen, b, fonts)
    _draw_arrows(screen, b)
    if b.drag is not None:
        surf = big[b.state.board[b.drag.sq]]
        lifted = pygame.transform.smoothscale(surf, (int(surf.get_width() * 1.08), int(surf.get_height() * 1.08)))
        shadow = pygame.Surface((SQ // 2 + 12, SQ // 4), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, 70), shadow.get_rect())
        screen.blit(shadow, shadow.get_rect(center=(b.drag.pos[0], b.drag.pos[1] + SQ // 3)))
        screen.blit(lifted, lifted.get_rect(center=(b.drag.pos[0], b.drag.pos[1] - 4)))
    choices = b.promotion_choices()
    if choices:
        _overlay(screen, pygame.Rect(BOARD_X, BOARD_Y, 8 * SQ, 8 * SQ), (4, 8, 20, 150))
        tray = choices[0][1].unionall([r for _, r in choices[1:]]).inflate(10, 10)
        screen.blit(_shadow_surface(tray.size, 10), (tray.x - SHADOW_PAD, tray.y - SHADOW_PAD + 4))
        pygame.draw.rect(screen, (244, 244, 240), tray, border_radius=10)
        white = shown.turn is WHITE
        for p, rect in choices:
            if rect.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(screen, (208, 228, 184), rect, border_radius=8)
            piece = p.upper() if white else p
            screen.blit(big[piece], big[piece].get_rect(center=rect.center))


def _arrow_shape(a: tuple[float, float], c: tuple[float, float], head: bool,
                 trim: float = 0.0) -> list[tuple[float, float]]:
    """Return the outline of a straight arrow from a to c: a shaft, and a pointed head at c if head is True.

    trim shortens the start, so the piece the arrow leaves stays readable.
    """
    dx, dy = c[0] - a[0], c[1] - a[1]
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    a = (a[0] + ux * trim, a[1] + uy * trim)
    px, py = -uy, ux
    w, hw, hl = SQ * 0.09, SQ * 0.22, SQ * 0.36   # half shaft width, half head width, head length
    end = (c[0] - ux * hl, c[1] - uy * hl) if head else (c[0] + ux * w, c[1] + uy * w)
    left = [(a[0] + px * w, a[1] + py * w), (end[0] + px * w, end[1] + py * w)]
    right = [(end[0] - px * w, end[1] - py * w), (a[0] - px * w, a[1] - py * w)]
    if not head:
        return left + right
    return left + [(end[0] + px * hw, end[1] + py * hw), c, (end[0] - px * hw, end[1] - py * hw)] + right


def _draw_arrows(screen: pygame.Surface, b: _Board) -> None:
    """Draw the right-drag arrows (and the one being drawn); a knight's arrow bends like the knight's move."""
    arrows = dict(b.arrows)
    hover = b.square_at(pygame.mouse.get_pos())
    if b.right_from is not None and hover is not None and hover != b.right_from:
        mods = pygame.key.get_mods()
        arrows.setdefault((b.right_from, hover),
                          "green" if mods & pygame.KMOD_SHIFT else "blue" if mods & pygame.KMOD_CTRL else "orange")
    if not arrows:
        return
    layer = pygame.Surface((8 * SQ, 8 * SQ), pygame.SRCALPHA)
    for (src, dst), colour in arrows.items():
        ra, rc = b.square_rect(src), b.square_rect(dst)
        a = (ra.centerx - BOARD_X, ra.centery - BOARD_Y)
        c = (rc.centerx - BOARD_X, rc.centery - BOARD_Y)
        df, dr = abs(src % 8 - dst % 8), abs(src // 8 - dst // 8)
        rgba = ARROW_COLOURS[colour]
        if {df, dr} == {1, 2}:   # a knight's jump: along the long side first, then the turn
            corner = (c[0], a[1]) if abs(c[0] - a[0]) > abs(c[1] - a[1]) else (a[0], c[1])
            pygame.draw.polygon(layer, rgba, _arrow_shape(a, corner, head=False, trim=SQ * 0.3))
            pygame.draw.polygon(layer, rgba, _arrow_shape(corner, c, head=True))
        else:
            pygame.draw.polygon(layer, rgba, _arrow_shape(a, c, head=True, trim=SQ * 0.3))
    screen.blit(layer, (BOARD_X, BOARD_Y))


HELP_ROWS: Final[tuple[tuple[str, str], ...]] = (
    ("Click or drag", "move a piece (while the AI thinks: premove)"),
    ("Right-click", "mark a square"),
    ("Right-drag", "draw an arrow (Shift green, Ctrl blue)"),
    ("Left / Right, wheel", "step through the moves"),
    ("Home / End", "first position / back to the game"),
    ("U  /  R  /  I", "undo  /  resign (press twice)  /  hint"),
    ("C  /  Shift+C", "copy FEN  /  copy PGN"),
    ("Space  /  D  /  S", "AI games: pause  /  delay  /  one step"),
    ("F  /  T  /  P  /  M", "flip  /  board  /  pieces  /  sound"),
    ("Enter  /  N", "after the game: rematch  /  new game"),
    ("F11  /  Esc", "full screen  /  quit"),
)
HELP_RECT: Final[pygame.Rect] = pygame.Rect(0, 0, 620, 64 + 34 * len(HELP_ROWS) + 46)


def _draw_help(screen: pygame.Surface, fonts: _Fonts) -> None:
    """Draw the shortcuts card in the middle of the window, over a dimmed page."""
    _overlay(screen, screen.get_rect(), (0, 0, 0, 160))
    card = HELP_RECT.copy()
    card.center = (WIDTH // 2, HEIGHT // 2)
    screen.blit(_shadow_surface(card.size, 16), (card.x - SHADOW_PAD, card.y - SHADOW_PAD + 6))
    pygame.draw.rect(screen, PANEL, card, border_radius=16)
    pygame.draw.rect(screen, BORDER, card, 1, border_radius=16)
    _text(screen, fonts.head, "Controls", TEXT, (card.x + 28, card.y + 20))
    for i, (keys, what) in enumerate(HELP_ROWS):
        y = card.y + 66 + i * 34
        if i % 2 == 0:
            pygame.draw.rect(screen, (44, 43, 40), (card.x + 14, y - 5, card.width - 28, 32), border_radius=6)
        _text(screen, fonts.coord, keys, GREEN, (card.x + 28, y + 1))
        _text(screen, fonts.small, what, DIM, (card.x + 224, y), width=card.width - 248)
    _text(screen, fonts.caption, "Press H, Esc or click to close", MUTED, (card.centerx, card.bottom - 26), center=True)


MODAL_IN: Final[float] = 0.22   # seconds the game-over card takes to fade and slide in


def _draw_modal(screen: pygame.Surface, b: _Board, fonts: _Fonts) -> None:
    """Draw the game-over card, fading and sliding it in during its first MODAL_IN seconds."""
    p = min(1.0, max(0.0, (time.monotonic() - b.outcome_t - 0.8) / MODAL_IN))
    if p >= 1.0:
        _draw_modal_card(screen, b, fonts)
        return
    p = 1 - (1 - p) ** 3   # ease out
    layer = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    _draw_modal_card(layer, b, fonts)
    layer.set_alpha(int(255 * p))
    screen.blit(layer, (0, int(18 * (1 - p))))


def _draw_modal_card(screen: pygame.Surface, b: _Board, fonts: _Fonts) -> None:
    """Draw the game-over card over the board: a coloured top edge, headline, reason and three buttons."""
    _overlay(screen, pygame.Rect(BOARD_X, BOARD_Y, 8 * SQ, 8 * SQ), (0, 0, 0, 150))
    screen.blit(_shadow_surface(MODAL.size, 16), (MODAL.x - SHADOW_PAD, MODAL.y - SHADOW_PAD + 6))
    pygame.draw.rect(screen, PANEL, MODAL, border_radius=16)
    o = b.outcome
    accent = AMBER if o is None or o.winner is None else BLUE if b.human is None else GREEN if o.winner == b.human else RED
    pygame.draw.rect(screen, accent, (MODAL.x, MODAL.y, MODAL.width, 10), border_top_left_radius=16,
                     border_top_right_radius=16)
    pygame.draw.rect(screen, BORDER, MODAL, 1, border_radius=16)
    head, reason = b.result_text()
    _text(screen, fonts.title, head, TEXT, (MODAL.centerx, MODAL.y + 72), center=True)
    moves = (len(b.moves) + 1) // 2
    _text(screen, fonts.bold, reason, DIM, (MODAL.centerx, MODAL.y + 122), center=True)
    _text(screen, fonts.caption, f"after {moves} move{'s' if moves != 1 else ''}", MUTED,
          (MODAL.centerx, MODAL.y + 152), center=True)
    _button(screen, fonts.bold, MODAL_REMATCH, "Rematch  (switch sides)", primary=True)
    _button(screen, fonts.bold, MODAL_NEW, "New game")
    _button(screen, fonts.bold, MODAL_CLOSE, "View board")


def eval_label(score: int) -> str:
    """Return a score (centipawns, White's view) as the bar shows it: "+1.3", "-0.4", "0.0", or "M3" / "-M3" for a mate."""
    if abs(score) >= MATE - 1000:
        moves = (MATE - abs(score) + 1) // 2
        return ("M" if score > 0 else "-M") + str(moves)
    if score == 0:
        return "0.0"
    return f"{score / 100:+.1f}"


def eval_share(score: int | None) -> float:
    """Return White's share of the evaluation bar for a score: 0.5 when level or unknown, near 1 when White wins."""
    if score is None:
        return 0.5
    if abs(score) >= MATE - 1000:
        return 1.0 if score > 0 else 0.0
    share = 1 / (1 + math.exp(-score / 250))
    return min(0.95, max(0.05, share))


def _draw_eval(screen: pygame.Surface, b: _Board, fonts: _Fonts) -> None:
    """Draw the evaluation bar left of the board: White's share from the bottom (from the top when flipped)."""
    rect = pygame.Rect(EVAL_X, BOARD_Y - FRAME, EVAL_W, 8 * SQ + 2 * FRAME)
    score = b.shown_eval()
    target, text = eval_share(score), (eval_label(score) if score is not None else "")
    if b.outcome is not None and b.view is None:   # the finished game: the result, not a score
        winner = b.outcome.winner
        target = 0.5 if winner is None else 1.0 if winner is WHITE else 0.0
        text = "½-½" if winner is None else "1-0" if winner is WHITE else "0-1"
        score = 0 if winner is None else 1 if winner is WHITE else -1
    b.eval_share += (target - b.eval_share) * 0.15   # ease toward the new value, frame by frame
    pygame.draw.rect(screen, (64, 62, 58), rect, border_radius=6)
    white_h = int(rect.height * b.eval_share)
    white_rect = pygame.Rect(rect.x, rect.y if b.flip else rect.bottom - white_h, rect.width, white_h)
    top_round, bottom_round = (6, 0) if b.flip else (0, 6)   # round only the bar's outer end, not the boundary
    pygame.draw.rect(screen, (240, 240, 236), white_rect, border_top_left_radius=top_round,
                     border_top_right_radius=top_round, border_bottom_left_radius=bottom_round,
                     border_bottom_right_radius=bottom_round)
    mid = rect.y + rect.height // 2
    pygame.draw.line(screen, AMBER, (rect.x, mid), (rect.right - 1, mid))   # the level line
    pygame.draw.rect(screen, BORDER, rect, 1, border_radius=6)
    if score is None:
        return
    white_ahead = score >= 0
    label = fonts.label.render(text.lstrip("+-"), True, (40, 40, 40) if white_ahead else (235, 235, 235))
    at_bottom = white_ahead != b.flip   # the number sits at the end of the leading side
    y = rect.bottom - label.get_height() - 6 if at_bottom else rect.y + 6
    screen.blit(label, label.get_rect(centerx=rect.centerx, y=y))


def _tiny_set(small: dict[str, pygame.Surface]) -> dict[str, pygame.Surface]:
    """Return the small piece surfaces shrunk for the captured-pieces row."""
    return {p: pygame.transform.smoothscale(s, (max(1, s.get_width() * 2 // 3), max(1, s.get_height() * 2 // 3)))
            for p, s in small.items()}


def _draw_bar(screen: pygame.Surface, b: _Board, fonts: _Fonts, small: dict[str, pygame.Surface], side: Color,
              y: int, waiting: bool, tiny: dict[str, pygame.Surface] | None = None) -> None:
    """Draw one player bar's content: avatar, name, turn marker, think-time bar, captured pieces, lead and clock."""
    bar = pygame.Rect(BAR_X, y, BAR_W, BAR_H)
    to_move = b.outcome is None and b.state.turn is side
    if to_move:  # the side to move gets a green outline
        pygame.draw.rect(screen, GREEN_EDGE, bar, 2, border_radius=10)
    avatar = pygame.Rect(bar.x + 10, y + 5, BAR_H - 10, BAR_H - 10)
    pygame.draw.rect(screen, (72, 70, 66) if side is WHITE else (214, 212, 206), avatar, border_radius=7)
    glyph = small["K" if side is WHITE else "k"]   # a Neo/SVG/glyph king
    screen.blit(glyph, glyph.get_rect(center=avatar.center))
    name = b.names[0 if side is WHITE else 1]
    _text(screen, fonts.bold, name, TEXT, (avatar.right + 14, y + 3))
    if to_move:
        thinking = b.thinking(waiting)
        label = "thinking" + "." * (int(time.monotonic() * 2) % 4) if thinking else "to move"
        pygame.draw.circle(screen, GREEN, (avatar.right + 20, y + BAR_H - 13), 4)
        _text(screen, fonts.caption, label, DIM, (avatar.right + 30, y + BAR_H - 22))
        cap = b.caps.get(side, b.cap)
        if thinking and cap > 0:  # how much of the AI's time cap has passed
            track = pygame.Rect(avatar.right + 14, y + BAR_H - 6, 180, 4)
            pygame.draw.rect(screen, (70, 68, 64), track, border_radius=2)
            share = min(1.0, (time.monotonic() - b.think_t0) / cap)
            pygame.draw.rect(screen, GREEN, (track.x, track.y, int(track.width * share), 4), border_radius=2)
    clock_rect = pygame.Rect(bar.right - 78, y + 8, 66, BAR_H - 16)
    paused = b.pace is not None and b.pace.paused
    active_clock = to_move and not paused and b.view is None
    pygame.draw.rect(screen, (52, 64, 44) if active_clock else (30, 29, 27), clock_rect, border_radius=6)
    pygame.draw.rect(screen, GREEN_EDGE if active_clock else BORDER, clock_rect, 1, border_radius=6)
    _text(screen, fonts.coord, format_clock(b.clock_seconds(side)), TEXT if active_clock else DIM,
          clock_rect.center, center=True)
    right = clock_rect.x - 14
    lead = b.lead if side is WHITE else -b.lead
    if lead > 0:  # the material difference sits just left of the clock pill
        text = fonts.small.render(f"+{lead}", True, DIM)
        right -= text.get_width()
        screen.blit(text, (right, y + BAR_H // 2 - text.get_height() // 2))
        right -= 8
    icons = tiny if tiny is not None else small
    pieces = b.captured[side]
    if pieces:  # one row of small icons on a subtle pill so dark captured pieces remain crisp on the dark bar
        left = avatar.right + 14 + max(fonts.bold.size(name)[0], 190) + 12
        width = icons[pieces[0]].get_width()
        step = max(4, min(width, (right - left - width) // max(1, len(pieces) - 1))) if len(pieces) > 1 else width
        row_w = step * (len(pieces) - 1) + width
        x = right - row_w
        pill = pygame.Rect(x - 6, y + 8, row_w + 12, BAR_H - 16)
        pygame.draw.rect(screen, (62, 60, 56) if side is WHITE else (48, 47, 43), pill, border_radius=6)
        for i, p in enumerate(pieces):
            glyph = icons[p]
            screen.blit(glyph, (x + i * step, y + BAR_H // 2 - glyph.get_height() // 2))


ROW_H: Final[int] = 30
ROWS_TOP: Final[int] = 54    # where the first move row starts inside the moves card


def _visible_rows() -> int:
    """Return how many move rows fit in the moves card above the playback bar."""
    return (MOVES_RECT.height - ROWS_TOP - NAV_H - 8) // ROW_H


def _first_row(b: _Board) -> int:
    """Return the first move row the list shows: the newest rows live, or around the move on show when reviewing."""
    rows, visible = (len(b.moves) + 1) // 2, _visible_rows()
    last_first = max(0, rows - visible)
    if b.view is None:
        return last_first
    return min(last_first, max(0, (b.view - 1) // 2 - visible // 2))


def _move_cells(b: _Board) -> list[tuple[int, pygame.Rect]]:
    """Return (move index, rectangle) for every move cell the list currently shows."""
    first, cells = _first_row(b), []
    for r in range(first, min((len(b.moves) + 1) // 2, first + _visible_rows())):
        y = MOVES_RECT.y + ROWS_TOP + (r - first) * ROW_H
        for k in (0, 1):
            if 2 * r + k < len(b.moves):
                cells.append((2 * r + k, pygame.Rect(MOVES_RECT.x + 72 + k * 118, y - 2, 112, ROW_H)))
    return cells


def _mini_button(screen: pygame.Surface, font: pygame.font.Font, rect: pygame.Rect, label: str,
                 enabled: bool = True) -> None:
    """Draw a compact flat pill button inside a card header."""
    hover = enabled and rect.collidepoint(pygame.mouse.get_pos())
    fill = (74, 72, 68) if hover else (50, 49, 45) if enabled else (42, 41, 38)
    pygame.draw.rect(screen, fill, rect, border_radius=6)
    pygame.draw.rect(screen, GREEN if hover else BORDER, rect, 1, border_radius=6)
    _text(screen, font, label, TEXT if hover else DIM if enabled else (96, 94, 90), rect.center, center=True)


def _nav_button(screen: pygame.Surface, rect: pygame.Rect, kind: str, enabled: bool) -> None:
    """Draw one playback icon button ("first", "prev", "next", "last") using crisp vector shapes."""
    hover = enabled and rect.collidepoint(pygame.mouse.get_pos())
    fill = (72, 70, 66) if hover else (48, 47, 43) if enabled else (41, 40, 37)
    pygame.draw.rect(screen, fill, rect, border_radius=6)
    if hover:
        pygame.draw.rect(screen, BORDER, rect, 1, border_radius=6)
    ink = TEXT if hover else DIM if enabled else (92, 90, 86)
    cx, cy = rect.center
    if kind == "first":
        pygame.draw.rect(screen, ink, (cx - 7, cy - 6, 2, 12))
        pygame.draw.polygon(screen, ink, [(cx - 3, cy), (cx + 6, cy - 6), (cx + 6, cy + 6)])
    elif kind == "prev":
        pygame.draw.polygon(screen, ink, [(cx - 5, cy), (cx + 5, cy - 6), (cx + 5, cy + 6)])
    elif kind == "next":
        pygame.draw.polygon(screen, ink, [(cx + 5, cy), (cx - 5, cy - 6), (cx - 5, cy + 6)])
    elif kind == "last":
        pygame.draw.polygon(screen, ink, [(cx + 3, cy), (cx - 6, cy - 6), (cx - 6, cy + 6)])
        pygame.draw.rect(screen, ink, (cx + 5, cy - 6, 2, 12))


def _draw_panel(screen: pygame.Surface, b: _Board, fonts: _Fonts, title: str, waiting: bool, sound_on: bool,
                small: dict[str, pygame.Surface] | None = None) -> None:
    """Draw the right-hand panel: heading, move list, playback bar, status card and the buttons."""
    lines, title_font = _title_lines(fonts, title)
    top = 8 if len(lines) == 2 else 16
    line_h = title_font.get_height() + 2
    for n, line in enumerate(lines):
        _text(screen, title_font, line, TEXT, (PANEL_X, top + n * line_h), width=PANEL_W)
    keys = "Space pause  ·  D delay  ·  F flip  ·  H help" if b.pace is not None else \
        "U undo  ·  R resign  ·  F flip  ·  P pieces"
    _text(screen, fonts.caption, keys, MUTED, (PANEL_X, 54 if len(lines) == 1 else top + 2 * line_h + 2), width=PANEL_W)
    _overline(screen, fonts.label, "Moves", DIM, (MOVES_RECT.x + 18, MOVES_RECT.y + 15))
    _mini_button(screen, fonts.label, BTN_FEN, "FEN", enabled=True)
    _mini_button(screen, fonts.label, BTN_PGN, "PGN", enabled=bool(b.moves))
    _mini_button(screen, fonts.label, BTN_HELP, "?", enabled=True)
    current = len(b.moves) - 1 if b.view is None else b.view - 1   # index of the move on show
    first, rows = _first_row(b), (len(b.moves) + 1) // 2
    if not b.moves:
        _text(screen, fonts.small, "No moves yet", MUTED,
              (MOVES_RECT.centerx, MOVES_RECT.y + (MOVES_RECT.height - NAV_H + 44) // 2), center=True)
    for r in range(first, min(rows, first + _visible_rows())):
        y = MOVES_RECT.y + ROWS_TOP + (r - first) * ROW_H
        if r % 2 == 0:
            pygame.draw.rect(screen, (44, 43, 40), (MOVES_RECT.x + 10, y - 2, PANEL_W - 20, ROW_H), border_radius=5)
        _text(screen, fonts.ui, f"{r + 1}.", MUTED, (MOVES_RECT.x + 20, y + 1))
    for i, rect in _move_cells(b):
        if i == current:
            pygame.draw.rect(screen, (74, 72, 67) if b.view is None else (88, 112, 70), rect, border_radius=5)
        elif rect.collidepoint(pygame.mouse.get_pos()):
            pygame.draw.rect(screen, (58, 57, 53), rect, border_radius=5)
        shown = figurine(b.moves[i]) if fonts.has_glyphs else b.moves[i]
        _text(screen, fonts.ui, shown, TEXT if i == current else (214, 212, 208), (rect.x + 10, rect.y + 4))
    if rows > _visible_rows():  # a thin scroll indicator on the right edge of the card
        track = pygame.Rect(MOVES_RECT.right - 12, MOVES_RECT.y + ROWS_TOP, 4, _visible_rows() * ROW_H)
        pygame.draw.rect(screen, (58, 57, 53), track, border_radius=2)
        thumb_h = max(20, int(track.height * _visible_rows() / rows))
        thumb_y = track.y + int((track.height - thumb_h) * first / max(1, rows - _visible_rows()))
        pygame.draw.rect(screen, DIM, (track.x, thumb_y, 4, thumb_h), border_radius=2)
    can_back = bool(b.moves) and b.view != 0
    can_fwd = b.view is not None
    _nav_button(screen, NAV_FIRST, "first", can_back)
    _nav_button(screen, NAV_PREV, "prev", can_back)
    _nav_button(screen, NAV_NEXT, "next", can_fwd)
    _nav_button(screen, NAV_LAST, "last", can_fwd)
    check = b.outcome is None and b.view is None and b.game.in_check(b.state)
    if b.view is not None:
        status, colour, stripe = f"Reviewing {b.view} / {len(b.moves)}", AMBER, AMBER
    elif b.failure and b.outcome is None:
        status, colour, stripe = "Stockfish stopped", RED, RED
    elif b.pace is not None and b.pace.paused and b.outcome is None:
        status, colour, stripe = "Paused", AMBER, AMBER
    elif b.outcome is not None:
        o = b.outcome
        accent = AMBER if o.winner is None else BLUE if b.human is None else GREEN if o.winner == b.human else RED
        status, colour, stripe = b.result_text()[0], accent, accent
    elif b.pending is not None:
        status, colour, stripe = "Choose a promotion piece", TEXT, AMBER
    elif waiting:
        side = "White" if b.state.turn is WHITE else "Black"
        status, colour, stripe = f"{side} to move", TEXT, RED if check else GREEN
    else:
        status, colour, stripe = f"{b.thinker()} is thinking" + "." * (int(time.monotonic() * 2) % 4), TEXT, BLUE
    pygame.draw.rect(screen, stripe, (STATUS_RECT.x + 12, STATUS_RECT.y + 16, 5, STATUS_RECT.height - 32),
                     border_radius=2)
    tx = STATUS_RECT.x + 32
    show_check_badge = check and waiting and b.pending is None and not b.failure
    _text(screen, fonts.bold, status, colour, (tx, STATUS_RECT.y + 16), width=PANEL_W - (116 if show_check_badge else 48))
    if show_check_badge:
        badge = pygame.Rect(STATUS_RECT.right - 74, STATUS_RECT.y + 17, 58, 24)
        pygame.draw.rect(screen, RED, badge, border_radius=6)
        _text(screen, fonts.label, "CHECK", TEXT, badge.center, center=True)
    detail = b.result_text()[1] if b.outcome is not None else b.info
    if b.view is not None:   # while reviewing, describe the move on show rather than the live game
        detail = f"{'White' if b.view % 2 == 1 else 'Black'} played {b.moves[b.view - 1]}" if b.view > 0 else \
            "The starting position"
    if b.failure and b.outcome is None and b.view is None:   # the reason takes the detail and the stats lines
        for k, line in enumerate(_wrap(fonts.small, b.failure, PANEL_W - 48)[:2]):
            _text(screen, fonts.small, line, DIM, (tx, STATUS_RECT.y + 52 + 22 * k), width=PANEL_W - 48)
    else:
        _text(screen, fonts.small, detail, DIM, (tx, STATUS_RECT.y + 52), width=PANEL_W - 48)
        _text(screen, fonts.caption, b.stats if b.view is None else "", MUTED, (tx, STATUS_RECT.y + 76),
              width=PANEL_W - 48)
    if b.view is not None:
        _text(screen, fonts.caption, "End: back to the game", MUTED, (tx, STATUS_RECT.y + 96))
    elif b.message:
        _text(screen, fonts.caption, b.message, AMBER, (tx, STATUS_RECT.y + 96), width=PANEL_W - 48)
    can_act = waiting and b.outcome is None and b.view is None
    armed = b.resign_until > time.monotonic()
    if b.pace is not None:  # AI vs AI has no human to undo or resign, so these two buttons pace the game
        _button(screen, fonts.bold, BTN_UNDO, "Resume" if b.pace.paused else "Pause", b.outcome is None,
                primary=b.pace.paused)
        _button(screen, fonts.bold, BTN_RESIGN, f"Delay: {b.pace.delay:g} s")
    else:
        _button(screen, fonts.bold, BTN_UNDO, "Undo", can_act)
        _button(screen, fonts.bold, BTN_RESIGN, "Sure?" if armed else "Resign", can_act, danger=armed)
    if b.pace is not None:
        _button(screen, fonts.bold, BTN_HINT, "Step", b.pace.paused and b.outcome is None and b.view is None)
    else:
        _button(screen, fonts.bold, BTN_HINT, "Thinking..." if b.hint_busy else "Hint", can_act and not b.hint_busy)
    _button(screen, fonts.bold, BTN_FLIP, "Flip board")
    _button(screen, fonts.bold, BTN_NEW, "New game", primary=b.outcome is not None)
    _button(screen, fonts.bold, BTN_SOUND, "")
    _speaker(screen, BTN_SOUND.center, sound_on)
    _button(screen, fonts.bold, BTN_THEME, "")
    _, bright, dusk = THEMES[b.prefs.theme]  # two little squares show the board colours of the theme
    for k, colour in enumerate((bright, dusk)):
        pygame.draw.rect(screen, colour, (BTN_THEME.centerx - 13 + k * 13, BTN_THEME.centery - 10, 13, 20),
                         border_top_left_radius=4 if k == 0 else 0, border_bottom_left_radius=4 if k == 0 else 0,
                         border_top_right_radius=4 if k == 1 else 0, border_bottom_right_radius=4 if k == 1 else 0)
    _button(screen, fonts.bold, BTN_PIECES, "")
    if small is not None and "N" in small:
        icon = pygame.transform.smoothscale(small["N"], (28, 28))
        screen.blit(icon, icon.get_rect(center=BTN_PIECES.center))
    else:
        _text(screen, fonts.bold, "♞" if fonts.has_glyphs else "N", TEXT, BTN_PIECES.center, center=True)
    _tooltip(screen, fonts, BTN_FEN, "Copy position FEN  (C)")
    _tooltip(screen, fonts, BTN_PGN, "Copy game PGN  (Shift+C)")
    _tooltip(screen, fonts, BTN_HELP, "Controls  (H)")
    _tooltip(screen, fonts, NAV_FIRST, "Start  (Home)")
    _tooltip(screen, fonts, NAV_PREV, "Previous move  (←)")
    _tooltip(screen, fonts, NAV_NEXT, "Next move  (→)")
    _tooltip(screen, fonts, NAV_LAST, "Live position  (End)")
    _tooltip(screen, fonts, BTN_SOUND, f"Sound {'on' if sound_on else 'off'}  (M)")
    _tooltip(screen, fonts, BTN_THEME, f"Board: {THEMES[b.prefs.theme][0]}  (T)")
    _tooltip(screen, fonts, BTN_PIECES, f"Pieces: {PIECE_STYLES[b.prefs.pieces]}  (P)")
    hint_tip = "One move while paused  (S)" if b.pace is not None else f"Suggest a move, {HINT_LEVEL.name} search  (I)"
    _tooltip(screen, fonts, BTN_HINT, hint_tip)


def _speaker(screen: pygame.Surface, center: tuple[int, int], on: bool) -> None:
    """Draw a small speaker: with sound waves when sound is on, crossed out when it is off."""
    x, y = center[0] - 7, center[1]
    pygame.draw.rect(screen, TEXT, (x - 5, y - 4, 5, 8))
    pygame.draw.polygon(screen, TEXT, [(x, y - 4), (x + 7, y - 10), (x + 7, y + 10), (x, y + 4)])
    if on:
        for r in (6, 10):
            pygame.draw.arc(screen, TEXT, (x + 7 - r, y - r, 2 * r, 2 * r), -0.8, 0.8, 2)
    else:
        pygame.draw.line(screen, RED, (x + 10, y - 5), (x + 19, y + 5), 3)
        pygame.draw.line(screen, RED, (x + 19, y - 5), (x + 10, y + 5), 3)


def _tooltip(screen: pygame.Surface, fonts: _Fonts, rect: pygame.Rect, text: str) -> None:
    """Draw a small dark label above rect while the mouse is over it."""
    if not rect.collidepoint(pygame.mouse.get_pos()):
        return
    label = fonts.caption.render(text, True, TEXT)
    box = label.get_rect().inflate(16, 10)
    box.midbottom = (rect.centerx, rect.y - 6)
    box.right = min(box.right, WIDTH - 8)
    pygame.draw.rect(screen, (20, 19, 18), box, border_radius=6)
    pygame.draw.rect(screen, BORDER, box, 1, border_radius=6)
    screen.blit(label, label.get_rect(center=box.center))


# ---- the game window --------------------------------------------------------------------------------------------
def _player_names(white: object, black: object, mode: Mode) -> tuple[str, str]:
    """Return the names shown in the player bars: "AI · Hard", "Stockfish · 1320", "You" or the colour for a human."""
    def name(p: object, fallback: str) -> str:
        if isinstance(p, AIPlayer):
            return f"AI · {p.level.name}"
        if isinstance(p, StockfishPlayer):
            return f"Stockfish · {p.elo}"
        return "You" if mode is Mode.HUMAN_VS_AI else fallback
    return name(white, "White"), name(black, "Black")


def _game_title(white: object, black: object, mode: Mode) -> str:
    """Return the heading of the side panel, for example "White: AI Hard  vs  Black: AI Easy"."""
    def who(p: object, colour: str) -> str:
        if isinstance(p, StockfishPlayer):
            return f"{colour}: Stockfish {p.elo}"
        return f"{colour}: AI {p.level.name}" if isinstance(p, AIPlayer) else f"{colour}: Human"
    if mode is Mode.HUMAN_VS_AI:
        ai = white if isinstance(white, AIPlayer) else black
        return f"Human vs AI · {ai.level.name}"  # type: ignore[attr-defined]
    if mode is Mode.HUMAN_VS_HUMAN:
        return "White vs Black"
    return f"{who(white, 'White')}  vs  {who(black, 'Black')}"


def _title_lines(fonts: _Fonts, title: str) -> tuple[list[str], pygame.font.Font]:
    """Return the lines and the font that show title inside the panel width without being cut off.

    A title that does not fit on one line at the heading size is split at "  vs  " into two lines at the smaller size.
    """
    if fonts.head.size(title)[0] <= PANEL_W:
        return [title], fonts.head
    if "  vs  " in title:
        left, right = title.split("  vs  ", 1)
        return [left, "vs  " + right], fonts.bold
    return [title], fonts.bold


def _board_click(board: _Board, send: Callable[[str], None], game: ChessGame, pos: tuple[int, int]) -> bool:
    """Handle a click on the board: pick the promotion piece, select a piece, or move it to a legal target.

    Returns True if the click was an illegal try (a piece is in hand and the square is not one of its targets).
    """
    for piece, rect in board.promotion_choices():
        if rect.collidepoint(pos) and board.pending is not None:
            send(game.move_to_uci(Move(board.pending[0], board.pending[1], piece)))
            return False
    if board.pending is not None:
        board.pending = None  # a click outside the picker cancels the promotion
        return False
    sq = board.square_at(pos)
    if sq is None:
        return False
    move = next((m for m in board.targets() if m.to_sq == sq), None)
    if move is not None and board.selected is not None:
        if move.promotion is not None:
            board.pending = (board.selected, sq)  # ask for the piece
        else:
            send(game.move_to_uci(move))
        return False
    if sq == board.selected:
        board.selected = None  # a second click on the piece puts it down
        return False
    if any(m.from_sq == sq for m in board.legal):
        board.selected = sq
        return False
    return board.selected is not None  # not a legal target, so nothing happens


def _drop(board: _Board, send: Callable[[str], None], game: ChessGame, pos: tuple[int, int]) -> bool:
    """Finish a drag: play the move if the drop square is a legal target. Returns True for an illegal drop."""
    drag, board.drag = board.drag, None
    if drag is None:
        return False
    sq = board.square_at(pos)
    if sq == drag.sq or sq is None:
        if sq == drag.sq and drag.was_selected and not drag.moved:
            board.selected = None  # a plain click on the selected piece puts it down
        return sq is None and drag.moved
    move = next((m for m in board.legal if m.from_sq == drag.sq and m.to_sq == sq), None)
    if move is None:
        return True
    if move.promotion is not None:
        board.pending = (drag.sq, sq)
    else:
        send(game.move_to_uci(move))
    return False


def _play_game(screen: pygame.Surface, clock: pygame.time.Clock, game: ChessGame, mode: Mode, level: Level,
               color: Color, verbose: bool, fonts: _Fonts | None = None, sounds: Sounds | None = None,
               prefs: _Prefs | None = None, black_level: Level | None = None) -> bool:
    """Run one game: the session in a worker thread, the pygame loop here.

    level is the AI's level (White's in AI vs AI); black_level is Black's level in AI vs AI (default: the same).

    Returns True if the player asked for a new game, False if the window was closed.
    """
    fonts = fonts if fonts is not None else _load_fonts()
    sounds = sounds if sounds is not None else Sounds()
    prefs = prefs if prefs is not None else _Prefs()
    big, small = _piece_sets(fonts, PIECE_STYLES[prefs.pieces])
    tiny = _tiny_set(small)
    static = _static_layer()
    events: queue.Queue = queue.Queue()  # type: ignore[type-arg]
    inbox: queue.Queue[str] = queue.Queue()
    waiting = threading.Event()  # set while the HumanPlayer is blocked on inbox
    abandoned = threading.Event()  # set when the window leaves this game, so the worker thread ends

    def input_fn(prompt: str) -> str:
        waiting.set()
        return inbox.get()

    def send(text: str) -> None:
        """Hand a line to the HumanPlayer, once per turn."""
        if waiting.is_set():
            waiting.clear()
            inbox.put(text)

    engines: list[StockfishPlayer] = []   # external processes this game owns; closed whenever the game ends or is left

    def close_engines() -> None:
        for engine in engines:
            engine.close()

    def leave() -> None:
        """Stop the worker thread: unblock a waiting human, make the next view call end the session, stop Stockfish."""
        abandoned.set()
        send("quit")
        close_engines()

    pace = _Pace() if mode in (Mode.AI_VS_AI, Mode.AI_VS_STOCKFISH) else None
    view = GuiView(events, abandoned, pace)
    if mode is Mode.AI_VS_STOCKFISH:   # our AI plays color; starting Stockfish takes a moment, so say so
        screen.blit(_backdrop(), (0, 0))
        _text(screen, fonts.head, "Starting Stockfish...", TEXT, (WIDTH // 2, HEIGHT // 2), center=True)
        pygame.display.flip()
        try:
            white, black = make_stockfish_players(level, color, prefs.stockfish_elo)
        except StockfishError as err:
            return _notice(screen, clock, fonts, *stockfish_notice(err))
        engines += [p for p in (white, black) if isinstance(p, StockfishPlayer)]
    elif mode is Mode.AI_VS_AI:  # two separate AI players, each with its own level and its own transposition table
        white, black = AIPlayer(level, "AI (White)"), AIPlayer(black_level or level, "AI (Black)")
    else:
        white, black = make_players(mode, level, color, input_fn, view.show_message)
    session = GameSession(game, white, black, view)
    names = _player_names(white, black, mode)
    human = color if mode is Mode.HUMAN_VS_AI else None
    flip = color is BLACK and mode in (Mode.HUMAN_VS_AI, Mode.AI_VS_STOCKFISH)   # the human, or our AI, at the bottom
    board = _Board(game, flip, verbose, names, human, level.time_cap, session.state, prefs=prefs, pace=pace)
    if mode is Mode.AI_VS_STOCKFISH:
        board.stockfish = color.other()

    def cap(p: object) -> float:
        if isinstance(p, StockfishPlayer):
            return p.movetime_ms / 1000
        return p.level.time_cap if isinstance(p, AIPlayer) else 0.0

    board.caps = {WHITE: cap(white), BLACK: cap(black)}
    board.apply(("state", session.state, None))
    board.sounds = ["start"]
    title = _game_title(white, black, mode)

    def worker() -> None:
        try:
            session.run()
        except _Stop:
            pass
        except StockfishError as err:   # Stockfish died or misbehaved mid-game: tell the window instead of crashing
            if not abandoned.is_set():
                events.put(("failed", str(err)))
        finally:
            close_engines()   # the game is over, quit or left: no Stockfish process outlives it

    threading.Thread(target=worker, daemon=True).start()

    def drain() -> None:
        while True:
            try:
                board.apply(events.get_nowait())
            except queue.Empty:
                return

    def ask_hint() -> None:
        """Search the position on show for the side to move in a helper thread; the answer comes back as an event."""
        if board.hint_busy or board.outcome is not None:
            return
        board.hint_busy = True
        state = board.state

        def search() -> None:
            tt = TranspositionTable() if HINT_LEVEL.use_tt else None   # a fresh table, never the AI player's
            result = alphabeta_search(game, state, HINT_LEVEL, tt, random.Random(0))
            events.put(("hint", state, result))

        threading.Thread(target=search, daemon=True).start()

    def resign() -> None:
        """Resign on the second press within three seconds; the first press only arms the button."""
        now = time.monotonic()
        if board.resign_until > now:
            board.resign_until = 0.0
            send("resign")
        else:
            board.resign_until = now + 3.0

    def cycle_pieces() -> None:
        """Switch to the next piece set (Neo -> Chessnut -> Glyphs)."""
        nonlocal big, small, tiny
        prefs.pieces = (prefs.pieces + 1) % len(PIECE_STYLES)
        big, small = _piece_sets(fonts, PIECE_STYLES[prefs.pieces])
        tiny = _tiny_set(small)

    def copy_fen() -> None:
        """Copy the FEN of the position on show to the clipboard and report it in the status card."""
        ok = _copy_text(export_fen(board))
        board.message = "FEN copied to clipboard" if ok else "Clipboard unavailable"

    def copy_pgn() -> None:
        """Copy the game's PGN to the clipboard and report it in the status card."""
        if not board.moves:
            return
        ok = _copy_text(format_pgn(board))
        board.message = "PGN copied to clipboard" if ok else "Clipboard unavailable"

    def toggle_pause() -> None:
        """Pause or resume AI vs AI while keeping the active clock accurate."""
        if pace is None:
            return
        now = time.monotonic()
        if not pace.paused and board.outcome is None and board.clock_t0 > 0.0:
            board.clocks[board.state.turn] += max(0.0, now - board.clock_t0)
        pace.toggle_pause()
        board.clock_t0 = now

    while True:
        drain()
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                leave()
                return False
            can_act = waiting.is_set() and board.outcome is None and board.view is None
            if board.help_open:   # the shortcuts card takes every key and click until it closes
                if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_h, pygame.K_ESCAPE, pygame.K_SLASH) or \
                        ev.type == pygame.MOUSEBUTTONDOWN:
                    board.help_open = False
                continue
            if ev.type == pygame.MOUSEWHEEL:
                if MOVES_RECT.collidepoint(pygame.mouse.get_pos()) or board.square_at(pygame.mouse.get_pos()) is not None:
                    board.step(-1 if ev.y > 0 else 1)   # wheel up goes back in the game
                continue
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    leave()
                    return False
                if board.modal_visible() and ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_n):
                    board.prefs.rematch = ev.key != pygame.K_n   # Enter: rematch; N: back to the menu
                    leave()
                    return True
                if ev.key in (pygame.K_h, pygame.K_SLASH):
                    board.help_open = True
                    board.drag = None
                    continue
                if ev.key == pygame.K_F11:
                    _toggle_fullscreen()
                elif ev.key == pygame.K_m:
                    sounds.toggle()
                elif ev.key == pygame.K_f:
                    board.flip = not board.flip
                elif ev.key == pygame.K_p:   # switch the piece set
                    cycle_pieces()
                elif ev.key == pygame.K_t:
                    board.prefs.theme = (board.prefs.theme + 1) % len(THEMES)
                elif ev.key == pygame.K_c:
                    if ev.mod & pygame.KMOD_SHIFT:
                        copy_pgn()
                    else:
                        copy_fen()
                elif ev.key == pygame.K_LEFT:
                    board.step(-1)
                elif ev.key == pygame.K_RIGHT:
                    board.step(1)
                elif ev.key == pygame.K_HOME:
                    board.set_view(0)
                elif ev.key == pygame.K_END:
                    board.set_view(None)
                elif pace is not None and ev.key == pygame.K_SPACE:
                    toggle_pause()
                elif pace is not None and ev.key == pygame.K_d:
                    pace.cycle_delay()
                elif pace is not None and ev.key == pygame.K_s:
                    pace.step()
                elif not can_act:
                    continue  # the other keys only count while a human is to move
                elif board.pending is not None:
                    piece = PROMOTION_KEYS.get(ev.key)
                    if piece is not None:
                        send(game.move_to_uci(Move(board.pending[0], board.pending[1], piece)))
                elif ev.key == pygame.K_u:
                    send("undo")
                elif ev.key == pygame.K_i:
                    ask_hint()
                elif ev.key == pygame.K_r:
                    resign()
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                drain()
                can_act = waiting.is_set() and board.outcome is None and board.view is None
                if board.modal_visible():
                    if MODAL_REMATCH.collidepoint(ev.pos):
                        board.prefs.rematch = True
                        leave()
                        return True
                    if MODAL_NEW.collidepoint(ev.pos):
                        leave()
                        return True
                    if MODAL_CLOSE.collidepoint(ev.pos):
                        board.modal_open = False
                    continue
                if BTN_NEW.collidepoint(ev.pos):
                    leave()
                    return True
                if board.square_at(ev.pos) is not None:
                    board.clear_annotations()   # a left click on the board wipes the marks and arrows
                cell = next((i for i, r in _move_cells(board) if r.collidepoint(ev.pos)), None)
                if cell is not None:
                    board.set_view(cell + 1)
                elif BTN_HELP.collidepoint(ev.pos):
                    board.help_open = True
                    board.drag = None
                elif BTN_FEN.collidepoint(ev.pos):
                    copy_fen()
                elif BTN_PGN.collidepoint(ev.pos):
                    copy_pgn()
                elif NAV_FIRST.collidepoint(ev.pos) and board.moves:
                    board.set_view(0)
                elif NAV_PREV.collidepoint(ev.pos) and board.moves:
                    board.step(-1)
                elif NAV_NEXT.collidepoint(ev.pos) and board.view is not None:
                    board.step(1)
                elif NAV_LAST.collidepoint(ev.pos) and board.view is not None:
                    board.set_view(None)
                elif BTN_SOUND.collidepoint(ev.pos):
                    sounds.toggle()
                elif BTN_THEME.collidepoint(ev.pos):
                    board.prefs.theme = (board.prefs.theme + 1) % len(THEMES)
                elif BTN_PIECES.collidepoint(ev.pos):
                    cycle_pieces()
                elif BTN_FLIP.collidepoint(ev.pos):
                    board.flip = not board.flip
                elif BTN_HINT.collidepoint(ev.pos):
                    if pace is not None:
                        pace.step()
                    elif can_act:
                        ask_hint()
                elif pace is not None and BTN_UNDO.collidepoint(ev.pos) and board.outcome is None:
                    toggle_pause()
                elif pace is not None and BTN_RESIGN.collidepoint(ev.pos):
                    pace.cycle_delay()
                elif BTN_UNDO.collidepoint(ev.pos) and can_act:
                    send("undo")
                elif BTN_RESIGN.collidepoint(ev.pos) and can_act:
                    resign()
                elif board.can_premove(waiting.is_set()):
                    sq = board.square_at(ev.pos)
                    own = WHITE_PIECES if board.human is WHITE else BLACK_PIECES
                    if sq is not None and board.state.board[sq] in own and sq != board.pre_selected:
                        board.drag = _Drag(sq, ev.pos, ev.pos, was_selected=False, premove=True)
                    board.premove_click(sq)
                elif can_act:
                    sq = board.square_at(ev.pos)
                    if board.pending is None and sq is not None and any(m.from_sq == sq for m in board.legal):
                        board.drag = _Drag(sq, ev.pos, ev.pos, was_selected=sq == board.selected)
                        board.selected = sq  # pick it up: it can be dragged, or left selected for a click
                    elif _board_click(board, send, game, ev.pos):
                        sounds.play("illegal")
                        board.flash_illegal(board.square_at(ev.pos))
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 3 and not board.modal_visible():
                board.drag = None   # a right click while dragging drops the drag, like chess.com
                board.premove = board.pre_selected = None   # and cancels a premove, like lichess
                board.right_from = board.square_at(ev.pos)
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 3:
                mods = pygame.key.get_mods()
                colour = "green" if mods & pygame.KMOD_SHIFT else "blue" if mods & pygame.KMOD_CTRL else "orange"
                board.annotate(board.right_from, board.square_at(ev.pos), colour)
                board.right_from = None
            elif ev.type == pygame.MOUSEMOTION and board.drag is not None:
                board.drag.pos = ev.pos
                if abs(ev.pos[0] - board.drag.origin[0]) + abs(ev.pos[1] - board.drag.origin[1]) > 6:
                    board.drag.moved = True
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and board.drag is not None and board.drag.premove:
                drag, board.drag = board.drag, None
                if drag.moved:
                    board.premove_click(board.square_at(ev.pos))   # dropped on a target sets the premove
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and board.drag is not None:
                if _drop(board, send, game, ev.pos):
                    sounds.play("illegal")
                    board.flash_illegal(board.square_at(ev.pos))
        if board.premove is not None and waiting.is_set():
            drain()   # the worker queues the new position before it waits, so after this the board is current
        if board.premove is not None and waiting.is_set() and board.outcome is None and board.view is None \
                and board.state.turn is board.human:
            move = board.take_premove()   # the AI has moved: play the premove at once if it is still legal
            if move is not None:
                send(game.move_to_uci(move))
        for name in board.sounds:
            sounds.play(name)
        board.sounds.clear()
        waiting_now = waiting.is_set()
        screen.blit(static, (0, 0))
        top, bottom = (WHITE, BLACK) if board.flip else (BLACK, WHITE)
        _draw_bar(screen, board, fonts, small, top, TOP_Y, waiting_now, tiny)
        _draw_bar(screen, board, fonts, small, bottom, BOTTOM_Y, waiting_now, tiny)
        _draw_board(screen, board, fonts, big, waiting_now)
        if board.eval_on:
            _draw_eval(screen, board, fonts)
        if board.modal_visible():
            _draw_modal(screen, board, fonts)
        _draw_panel(screen, board, fonts, title, waiting_now, sounds.enabled, small)
        if board.help_open:
            _draw_help(screen, fonts)
        pygame.display.flip()
        mouse = pygame.mouse.get_pos()
        over_square = board.square_at(mouse)
        hand = board.drag is not None or any(
            r.collidepoint(mouse) for r in ((MODAL_REMATCH, MODAL_NEW, MODAL_CLOSE) if board.modal_visible()
                                            else (BTN_UNDO, BTN_RESIGN, BTN_HINT, BTN_FLIP, BTN_SOUND, BTN_NEW,
                                                  BTN_THEME, BTN_PIECES, BTN_FEN, BTN_PGN, BTN_HELP,
                                                  NAV_FIRST, NAV_PREV, NAV_NEXT, NAV_LAST))) or any(
            r.collidepoint(mouse) for _, r in _move_cells(board))
        if not hand and waiting_now and board.outcome is None and over_square is not None:
            hand = (any(m.from_sq == over_square for m in board.legal)
                    or any(m.to_sq == over_square for m in board.targets()))
        _set_cursor(hand)
        clock.tick(FPS)


def run_gui(verbose: bool = False) -> None:
    """Open the window, show the mode and level menu, and play one game (New game goes back to the menu)."""
    pygame.init()
    try:
        os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "linear")  # smooth, not blocky, when the window is scaled
        try:  # SCALED keeps our fixed layout and stretches it to any window size, with letterboxing
            screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED | pygame.RESIZABLE)
        except pygame.error:
            screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
        pygame.display.set_caption("Chess AI")
        clock = pygame.time.Clock()
        fonts, sounds, prefs = _load_fonts(), Sounds(), _Prefs()
        choice: tuple[Mode, Level, Level, Color] | None = None
        while True:
            if prefs.rematch and choice is not None:   # Rematch skips the menu and switches sides
                prefs.rematch = False
                choice = rematch_choice(choice)
            else:
                prefs.rematch = False
                choice = _menu(screen, clock, fonts)
                if isinstance(choice, MenuChoice) and choice[0] is Mode.AI_VS_STOCKFISH:
                    prefs.stockfish_elo = choice.elo
            if choice is None:
                break
            mode, level, black_level, color = choice
            if not _play_game(screen, clock, ChessGame(), mode, level, color, verbose, fonts, sounds, prefs,
                              black_level):
                break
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
