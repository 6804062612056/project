"""Pygame rendering and input for Thai Checkers (Mak-hot).

Everything is drawn with pygame geometric primitives; no image or audio files are loaded.
All rules live in game_logic.py and the computer opponent lives in ai.py.
"""
import random
from typing import List, Optional, Tuple

import pygame

import ai
from ai import Difficulty
from game_logic import BLACK, BOARD_SIZE, WHITE, Game, Piece, Pos, is_dark

SQUARE = 75
BOARD_X = 20
BOARD_Y = 20
BOARD_PX = SQUARE * BOARD_SIZE
HUD_X = BOARD_X + BOARD_PX + 25
HUD_W = 245
WIDTH = HUD_X + HUD_W + 20
HEIGHT = BOARD_Y + BOARD_PX + 20
FPS = 60
BOT_COLOR = BLACK         # in bot modes the human plays White and moves first
BOT_DELAY_MS = 450        # short pause so the bot's move is visible

COL_BG = (34, 30, 28)
COL_FRAME = (74, 46, 26)
COL_LIGHT = (236, 216, 176)
COL_DARK = (122, 76, 44)
COL_TEXT = (238, 232, 222)
COL_MUTED = (160, 150, 140)
COL_PANEL = (52, 46, 42)
COL_WHITE_PIECE = (246, 244, 236)
COL_BLACK_PIECE = (42, 40, 44)
COL_PIECE_EDGE = (20, 18, 16)
COL_GOLD = (230, 185, 60)
COL_SELECT = (255, 214, 64)
COL_MOVE = (92, 210, 120)
COL_CAPTURE = (230, 70, 70)
COL_BUTTON = (92, 64, 44)
COL_BUTTON_HOVER = (120, 88, 60)
COL_OUTLINE_IDLE = (84, 76, 70)


def draw_crown(surface: pygame.Surface, center: Tuple[int, int], size: float) -> None:
    cx, cy = center
    w = size
    h = size
    points = [
        (cx - w, cy + h * 0.45),
        (cx - w, cy - h * 0.25),
        (cx - w * 0.5, cy + h * 0.1),
        (cx, cy - h * 0.5),
        (cx + w * 0.5, cy + h * 0.1),
        (cx + w, cy - h * 0.25),
        (cx + w, cy + h * 0.45),
    ]
    pygame.draw.polygon(surface, COL_GOLD, points)
    pygame.draw.rect(surface, COL_GOLD,
                     pygame.Rect(cx - w, cy + h * 0.45, 2 * w, h * 0.22), border_radius=3)
    for px, py in ((cx - w, cy - h * 0.25), (cx, cy - h * 0.5), (cx + w, cy - h * 0.25)):
        pygame.draw.circle(surface, COL_GOLD, (int(px), int(py)), max(2, int(size * 0.14)))


def draw_piece(surface: pygame.Surface, piece: Piece, center: Tuple[int, int], radius: int) -> None:
    fill = COL_WHITE_PIECE if piece.color == WHITE else COL_BLACK_PIECE
    shadow = (center[0] + 2, center[1] + 4)
    pygame.draw.circle(surface, (0, 0, 0), shadow, radius)
    pygame.draw.circle(surface, fill, center, radius)
    pygame.draw.circle(surface, COL_PIECE_EDGE, center, radius, 3)
    if piece.king:
        pygame.draw.circle(surface, COL_GOLD, center, int(radius * 0.66), 3)
        draw_crown(surface, (center[0], center[1] - 1), radius * 0.36)


class App:
    def __init__(self) -> None:
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Thai Checkers (Mak-hot)")
        self.clock = pygame.time.Clock()
        self.rng = random.Random()
        self.font_big = pygame.font.SysFont("segoeui", 30, bold=True)
        self.font = pygame.font.SysFont("segoeui", 20)
        self.font_bold = pygame.font.SysFont("segoeui", 20, bold=True)
        self.font_small = pygame.font.SysFont("segoeui", 15)
        self.font_banner = self._fit_font("MANDATORY CAPTURE", HUD_W - 40 - 16, 20)

        self.restart_rect = pygame.Rect(HUD_X + 20, BOARD_Y + BOARD_PX - 70, HUD_W - 40, 46)
        self.menu_rect = pygame.Rect(HUD_X + 20, BOARD_Y + BOARD_PX - 126, HUD_W - 40, 46)
        self.play_again_rect = pygame.Rect(0, 0, 200, 50)
        self.play_again_rect.center = (WIDTH // 2, HEIGHT // 2 + 50)
        self.overlay_menu_rect = pygame.Rect(0, 0, 200, 50)
        self.overlay_menu_rect.center = (WIDTH // 2, HEIGHT // 2 + 115)

        # Main menu: (label, bot difficulty or None for 2-player)
        self.menu_options: List[Tuple[pygame.Rect, str, Optional[Difficulty]]] = []
        options = [("2 Players (pass and play)", None),
                   ("vs Bot - Easy", ai.EASY),
                   ("vs Bot - Medium", ai.MEDIUM),
                   ("vs Bot - Hard", ai.HARD)]
        for i, (label, diff) in enumerate(options):
            rect = pygame.Rect(0, 0, 340, 54)
            rect.center = (WIDTH // 2, 270 + i * 72)
            self.menu_options.append((rect, label, diff))

        self.in_menu = True
        self.bot: Optional[Difficulty] = None
        self.bot_due: Optional[int] = None
        self.game = Game()
        self.selected: Optional[Pos] = None

    @staticmethod
    def _fit_font(text: str, max_width: int, start_size: int) -> pygame.font.Font:
        """Return the largest bold Segoe UI font (<= start_size) whose text fits max_width."""
        size = start_size
        while True:
            font = pygame.font.SysFont("segoeui", size, bold=True)
            if font.size(text)[0] <= max_width or size <= 8:
                return font
            size -= 1

    # -- game control -----------------------------------------------------------

    def new_game(self) -> None:
        self.game = Game()
        self.selected = None
        self.bot_due = None

    def start_game(self, bot: Optional[Difficulty]) -> None:
        self.bot = bot
        self.in_menu = False
        self.new_game()

    def go_to_menu(self) -> None:
        self.in_menu = True
        self.bot = None
        self.new_game()

    def _bot_to_move(self) -> bool:
        return (self.bot is not None and not self.in_menu
                and self.game.winner is None and self.game.turn == BOT_COLOR)

    def update(self, now_ms: int) -> None:
        """Advance the bot. Called once per frame."""
        if not self._bot_to_move():
            self.bot_due = None
            return
        if self.bot_due is None:
            self.bot_due = now_ms + BOT_DELAY_MS
        elif now_ms >= self.bot_due:
            move = ai.choose_move(self.game.board, BOT_COLOR, self.bot, self.rng)
            if move is not None:
                self.game.make_move(move)
            self.bot_due = None
            self.selected = None

    # -- coordinate helpers -------------------------------------------------

    @staticmethod
    def square_rect(pos: Pos) -> pygame.Rect:
        r, c = pos
        return pygame.Rect(BOARD_X + c * SQUARE, BOARD_Y + r * SQUARE, SQUARE, SQUARE)

    @staticmethod
    def square_at(pt: Tuple[int, int]) -> Optional[Pos]:
        x, y = pt[0] - BOARD_X, pt[1] - BOARD_Y
        if 0 <= x < BOARD_PX and 0 <= y < BOARD_PX:
            return (y // SQUARE, x // SQUARE)
        return None

    # -- input ----------------------------------------------------------------

    def handle_click(self, pt: Tuple[int, int]) -> None:
        if self.in_menu:
            for rect, _label, diff in self.menu_options:
                if rect.collidepoint(pt):
                    self.start_game(diff)
            return

        if self.game.winner is not None:
            if self.play_again_rect.collidepoint(pt):
                self.new_game()
            elif self.overlay_menu_rect.collidepoint(pt):
                self.go_to_menu()
            return
        if self.menu_rect.collidepoint(pt):
            self.go_to_menu()
            return
        if self.restart_rect.collidepoint(pt):
            self.new_game()
            return
        if self._bot_to_move():
            return  # wait for the bot

        square = self.square_at(pt)
        if square is None:
            self.selected = None
            return

        if self.selected is not None:
            if square == self.selected:
                self.selected = None
                return
            if self.game.try_move(self.selected, square) is not None:
                self.selected = None
                return

        self.selected = square if self.game.moves_from(square) else None

    def handle_key(self, key: int) -> bool:
        """Return False if the game should quit."""
        if key == pygame.K_ESCAPE:
            return False
        if key == pygame.K_r and not self.in_menu:
            self.new_game()
        elif key == pygame.K_m and not self.in_menu:
            self.go_to_menu()
        return True

    def run(self) -> None:
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)
                elif event.type == pygame.KEYDOWN:
                    running = self.handle_key(event.key)
            self.update(pygame.time.get_ticks())
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)

    # -- drawing --------------------------------------------------------------

    def draw(self) -> None:
        mouse = pygame.mouse.get_pos()
        self.screen.fill(COL_BG)
        if self.in_menu:
            self._draw_menu(mouse)
            return
        self._draw_board()
        self._draw_hud(mouse)
        if self.game.winner is not None:
            self._draw_game_over(mouse)

    def _draw_menu(self, mouse: Tuple[int, int]) -> None:
        self._text("Thai Checkers", self.font_big, COL_TEXT, center=(WIDTH // 2, 110))
        self._text("Mak-hot", self.font, COL_MUTED, center=(WIDTH // 2, 150))
        self._text("Choose a mode", self.font, COL_MUTED, center=(WIDTH // 2, 200))
        for rect, label, _diff in self.menu_options:
            hovered = rect.collidepoint(mouse)
            pygame.draw.rect(self.screen, COL_BUTTON_HOVER if hovered else COL_BUTTON,
                             rect, border_radius=10)
            self._text(label, self.font_bold, COL_TEXT, center=rect.center)
        self._text("In bot modes you play White and move first.",
                   self.font_small, COL_MUTED, center=(WIDTH // 2, 540))
        self._text("Bot levels: Easy plays loosely, Hard searches 5 moves ahead.",
                   self.font_small, COL_MUTED, center=(WIDTH // 2, 565))

    def _draw_board(self) -> None:
        frame = pygame.Rect(BOARD_X - 8, BOARD_Y - 8, BOARD_PX + 16, BOARD_PX + 16)
        pygame.draw.rect(self.screen, COL_FRAME, frame, border_radius=10)

        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                color = COL_DARK if is_dark((r, c)) else COL_LIGHT
                pygame.draw.rect(self.screen, color, self.square_rect((r, c)))

        if self.game.mandatory_capture():
            for pos in self.game.capturing_pieces():
                pygame.draw.rect(self.screen, COL_CAPTURE,
                                 self.square_rect(pos).inflate(-6, -6), 4)

        destinations = self.game.destinations(self.selected) if self.selected else {}
        if self.selected is not None:
            pygame.draw.rect(self.screen, COL_SELECT,
                             self.square_rect(self.selected).inflate(-4, -4), 4)
        for end, move in destinations.items():
            center = self.square_rect(end).center
            ring = COL_CAPTURE if move.is_capture else COL_MOVE
            pygame.draw.circle(self.screen, ring, center, SQUARE // 3, 4)
            pygame.draw.circle(self.screen, ring, center, 7)

        radius = SQUARE // 2 - 8
        for pos, piece in self.game.board.items():
            draw_piece(self.screen, piece, self.square_rect(pos).center, radius)

    def _player_label(self, color: str) -> str:
        name = "White" if color == WHITE else "Black"
        if self.bot is None:
            return name
        return f"{name} (You)" if color != BOT_COLOR else f"{name} (Bot)"

    def _draw_hud(self, mouse: Tuple[int, int]) -> None:
        panel = pygame.Rect(HUD_X, BOARD_Y, HUD_W, BOARD_PX)
        pygame.draw.rect(self.screen, COL_PANEL, panel, border_radius=12)
        x = HUD_X + 20
        y = BOARD_Y + 18

        self._text("Thai Checkers", self.font_big, COL_TEXT, topleft=(x, y))
        y += 38
        mode = "2 players" if self.bot is None else f"vs Bot ({self.bot.name})"
        self._text(f"Mak-hot  |  {mode}", self.font_small, COL_MUTED, topleft=(x, y))
        y += 40

        # Current turn
        self._text("Current turn", self.font, COL_MUTED, topleft=(x, y))
        y += 32
        turn = self.game.turn
        self._draw_disc(turn, (x + 14, y + 14), 14)
        self._text(self._player_label(turn), self.font_bold, COL_TEXT, topleft=(x + 40, y + 4))
        y += 56

        # Remaining pieces
        self._text("Pieces left", self.font, COL_MUTED, topleft=(x, y))
        y += 32
        counts = self.game.piece_counts()
        for color in (WHITE, BLACK):
            self._draw_disc(color, (x + 14, y + 12), 11)
            self._text(f"{self._player_label(color)}: {counts[color]}", self.font, COL_TEXT,
                       topleft=(x + 40, y))
            y += 32
        y += 14

        # Mandatory capture indicator
        banner = pygame.Rect(x, y, HUD_W - 40, 66)
        if self.game.mandatory_capture():
            pygame.draw.rect(self.screen, COL_CAPTURE, banner, border_radius=10)
            self._text("MANDATORY CAPTURE", self.font_banner, (255, 255, 255),
                       center=(banner.centerx, banner.y + 22))
            self._text("You must jump an enemy", self.font_small, (255, 235, 235),
                       center=(banner.centerx, banner.y + 46))
        else:
            pygame.draw.rect(self.screen, COL_OUTLINE_IDLE, banner, 2, border_radius=10)
            self._text("No capture required", self.font_small, COL_MUTED,
                       center=banner.center)
        y += 82

        if self._bot_to_move():
            self._text("Bot is thinking...", self.font_bold, COL_GOLD, topleft=(x, y))
        else:
            hint = ["Click a piece, then a",
                    "highlighted square.",
                    "R restart  M menu  Esc quit"]
            for line in hint:
                self._text(line, self.font_small, COL_MUTED, topleft=(x, y))
                y += 20

        self._draw_button(self.menu_rect, "Main Menu", mouse)
        self._draw_button(self.restart_rect, "Restart", mouse)

    def _draw_button(self, rect: pygame.Rect, label: str, mouse: Tuple[int, int]) -> None:
        hovered = rect.collidepoint(mouse)
        pygame.draw.rect(self.screen, COL_BUTTON_HOVER if hovered else COL_BUTTON,
                         rect, border_radius=8)
        self._text(label, self.font_bold, COL_TEXT, center=rect.center)

    def _draw_game_over(self, mouse: Tuple[int, int]) -> None:
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 170))
        self.screen.blit(shade, (0, 0))

        panel = pygame.Rect(0, 0, 440, 310)
        panel.center = (WIDTH // 2, HEIGHT // 2)
        pygame.draw.rect(self.screen, COL_PANEL, panel, border_radius=16)
        pygame.draw.rect(self.screen, COL_GOLD, panel, 3, border_radius=16)

        winner = "White" if self.game.winner == WHITE else "Black"
        if self.bot is not None:
            winner += " (You)" if self.game.winner != BOT_COLOR else " (Bot)"
        self._text("GAME OVER", self.font_big, COL_GOLD, center=(panel.centerx, panel.top + 40))
        self._text(f"{winner} wins!", self.font_big, COL_TEXT,
                   center=(panel.centerx, panel.top + 90))
        self._text(self.game.end_reason, self.font_small, COL_MUTED,
                   center=(panel.centerx, panel.top + 125))

        self._draw_button(self.play_again_rect, "Play Again", mouse)
        self._draw_button(self.overlay_menu_rect, "Main Menu", mouse)

    def _draw_disc(self, color: str, center: Tuple[int, int], radius: int) -> None:
        fill = COL_WHITE_PIECE if color == WHITE else COL_BLACK_PIECE
        pygame.draw.circle(self.screen, fill, center, radius)
        pygame.draw.circle(self.screen, COL_PIECE_EDGE, center, radius, 2)

    def _text(self, text: str, font: pygame.font.Font, color: Tuple[int, int, int],
              topleft: Optional[Tuple[int, int]] = None,
              center: Optional[Tuple[int, int]] = None) -> pygame.Rect:
        surf = font.render(text, True, color)
        rect = surf.get_rect()
        if center is not None:
            rect.center = center
        else:
            rect.topleft = topleft
        self.screen.blit(surf, rect)
        return rect
