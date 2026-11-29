"""Royal Chess: a small, polished chess app for a Python OOP project.

Install once with:  python -m pip install pygame-ce chess
Run with:          python royal_chess.py

Rules and legal moves are provided by python-chess. The interface, rendering,
move animation, and a small alpha-beta computer opponent are written here.
"""

import math
import json
import queue
import random
import threading
import time
from pathlib import Path

try:
    import chess
    import pygame
except ImportError as error:
    print("A package is missing. In the VS Code terminal run:")
    print("python -m pip install pygame-ce chess")
    print(f"Details: {error}")
    raise SystemExit(1)


pygame.init()
pygame.display.set_caption("Royal Chess | The King's Table")

WIDTH, HEIGHT = 1320, 860
SCREEN = pygame.display.set_mode((WIDTH, HEIGHT))
CLOCK = pygame.time.Clock()
FPS = 60

BOARD_X, BOARD_Y, BOARD_SIZE = 52, 142, 640
CELL = BOARD_SIZE // 8
PANEL_X, PANEL_Y, PANEL_W = 735, 142, 530

PALETTES = [
    {"name": "Royal Burgundy", "bg": (19, 21, 34), "panel": (31, 33, 48),
     "panel2": (39, 40, 57), "light": (229, 211, 173), "dark": (105, 43, 57),
     "gold": (218, 177, 91), "ink": (31, 26, 32), "ivory": (248, 239, 215),
     "muted": (176, 169, 158), "red": (192, 73, 74), "green": (108, 163, 125)},
    {"name": "Midnight Blue", "bg": (15, 25, 40), "panel": (24, 40, 60),
     "panel2": (33, 53, 76), "light": (220, 216, 196), "dark": (47, 81, 111),
     "gold": (211, 183, 112), "ink": (25, 31, 40), "ivory": (245, 240, 221),
     "muted": (164, 183, 194), "red": (191, 77, 78), "green": (93, 157, 131)},
    {"name": "Forest Court", "bg": (20, 29, 27), "panel": (32, 44, 40),
     "panel2": (42, 57, 50), "light": (229, 218, 188), "dark": (65, 91, 72),
     "gold": (210, 176, 96), "ink": (28, 32, 29), "ivory": (246, 239, 216),
     "muted": (177, 185, 164), "red": (187, 74, 72), "green": (103, 157, 116)},
]

WHITE_GLYPHS = {
    chess.KING: "♔", chess.QUEEN: "♕", chess.ROOK: "♖",
    chess.BISHOP: "♗", chess.KNIGHT: "♘", chess.PAWN: "♙",
}
BLACK_GLYPHS = {
    chess.KING: "♚", chess.QUEEN: "♛", chess.ROOK: "♜",
    chess.BISHOP: "♝", chess.KNIGHT: "♞", chess.PAWN: "♟",
}
PIECE_NAMES = {
    chess.KING: "King", chess.QUEEN: "Queen", chess.ROOK: "Rook",
    chess.BISHOP: "Bishop", chess.KNIGHT: "Knight", chess.PAWN: "Pawn",
}
PIECE_VALUE = {
    chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 335,
    chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0,
}
LEVELS = [
    ("Apprentice", "A relaxed first opponent", 1, 2500),
    ("Squire", "Thinks a few moves ahead", 2, 10000),
    ("Knight", "Looks for tactics and threats", 3, 35000),
    ("Grandmaster", "Searches deeper before moving", 4, 90000),
]
FONT_STYLES = [
    ("Royal", "Georgia", "Segoe UI"),
    ("Classic", "Palatino Linotype", "Palatino Linotype"),
    ("Modern", "Segoe UI", "Segoe UI"),
]


class SoundManager:
    """Loads optional local audio files and controls music/effect volumes."""

    def __init__(self, project_dir):
        self.project_dir = Path(project_dir)
        self.music_volume = 0.28
        self.effects_volume = 0.62
        self.music_enabled = True
        self.effects_enabled = True
        self.available = False
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            self.available = True
            sound_dir = self.project_dir / "assets" / "sounds"
            for key in ("click", "select", "move", "capture", "check", "mate"):
                path = sound_dir / f"{key}.wav"
                if path.exists():
                    self.sounds[key] = pygame.mixer.Sound(str(path))
            self.music_path = self.project_dir / "assets" / "music" / "royal_ambient.wav"
        except pygame.error:
            self.available = False
            self.music_path = None

    def start_music(self):
        if not self.available or not self.music_enabled or not self.music_path:
            return
        if not self.music_path.exists():
            return
        try:
            if not pygame.mixer.music.get_busy():
                pygame.mixer.music.load(str(self.music_path))
                pygame.mixer.music.play(-1, fade_ms=900)
            pygame.mixer.music.set_volume(self.music_volume)
        except pygame.error:
            pass

    def play(self, name):
        if self.available and self.effects_enabled and name in self.sounds:
            self.sounds[name].set_volume(self.effects_volume)
            self.sounds[name].play()

    def set_music_volume(self, value):
        self.music_volume = clamp(float(value), 0.0, 1.0)
        if self.available:
            pygame.mixer.music.set_volume(self.music_volume if self.music_enabled else 0.0)

    def set_effects_volume(self, value):
        self.effects_volume = clamp(float(value), 0.0, 1.0)

    def toggle_music(self):
        self.music_enabled = not self.music_enabled
        if self.music_enabled:
            self.start_music()
        elif self.available:
            pygame.mixer.music.fadeout(350)

    def toggle_effects(self):
        self.effects_enabled = not self.effects_enabled


def clamp(value, low, high):
    return max(low, min(high, value))


def ease_out(t):
    return 1 - (1 - t) ** 3


class RoyalChess:
    def __init__(self):
        self.screen = SCREEN
        self.project_dir = Path(__file__).resolve().parent
        self.sound = SoundManager(self.project_dir)
        self.preferences_path = self.project_dir / "settings.json"
        self.palette_index = 0
        self.font_style_index = 0
        self.scene = "menu"
        self.board = chess.Board()
        self.mode = "local"
        self.level = 0
        self.flipped = False
        self.selected = None
        self.legal_targets = []
        self.last_move = None
        self.move_sans = []
        self.captured_by = {chess.WHITE: [], chess.BLACK: []}
        self.animation = None
        self.particles = []
        self.buttons = {}
        self.hover_name = None
        self.notice = ""
        self.notice_until = 0.0
        self.promotion_moves = None
        self.promotion_rects = []
        self.slider_rects = []
        self.thinking = False
        self.resigned_by = None
        self.draw_claimed = False
        self.ai_queue = queue.Queue()
        self.game_token = 0
        self.started_at = time.time()
        self.load_preferences()
        self.build_fonts()
        self.sound.start_music()

    def build_fonts(self):
        _style, heading_family, body_family = FONT_STYLES[self.font_style_index]
        self.fonts = {
            "tiny": pygame.font.SysFont(body_family, 14),
            "small": pygame.font.SysFont(body_family, 17),
            "body": pygame.font.SysFont(body_family, 20),
            "medium": pygame.font.SysFont(heading_family, 24, bold=True),
            "title": pygame.font.SysFont(heading_family, 38, bold=True),
            "hero": pygame.font.SysFont(heading_family, 58, bold=True),
            "piece": pygame.font.SysFont("Segoe UI Symbol", 72),
            "piece_menu": pygame.font.SysFont("Segoe UI Symbol", 34),
            "piece_small": pygame.font.SysFont("Segoe UI Symbol", 27),
            "coordinate": pygame.font.SysFont("Georgia", 15, bold=True),
        }

    def load_preferences(self):
        try:
            data = json.loads(self.preferences_path.read_text(encoding="utf-8"))
            self.palette_index = int(data.get("palette", 0)) % len(PALETTES)
            self.font_style_index = int(data.get("font_style", 0)) % len(FONT_STYLES)
            self.sound.music_volume = clamp(float(data.get("music_volume", 0.28)), 0, 1)
            self.sound.effects_volume = clamp(float(data.get("effects_volume", 0.62)), 0, 1)
            self.sound.music_enabled = bool(data.get("music_enabled", True))
            self.sound.effects_enabled = bool(data.get("effects_enabled", True))
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass

    def save_preferences(self):
        data = {
            "palette": self.palette_index,
            "font_style": self.font_style_index,
            "music_volume": self.sound.music_volume,
            "effects_volume": self.sound.effects_volume,
            "music_enabled": self.sound.music_enabled,
            "effects_enabled": self.sound.effects_enabled,
        }
        try:
            self.preferences_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError:
            pass

    def cycle_font(self):
        self.font_style_index = (self.font_style_index + 1) % len(FONT_STYLES)
        self.build_fonts()
        self.save_preferences()

    @property
    def p(self):
        return PALETTES[self.palette_index]

    def say(self, message, seconds=2.6):
        self.notice = message
        self.notice_until = time.time() + seconds

    def add_button(self, name, rect, label, action, *, accent=False, small=False,
                   enabled=True):
        rect = pygame.Rect(rect)
        self.buttons[name] = (rect, action, enabled)
        mouse_over = rect.collidepoint(pygame.mouse.get_pos())
        p = self.p
        fill = p["gold"] if accent else (p["panel2"] if enabled else p["panel"])
        if mouse_over and enabled:
            fill = tuple(min(255, c + 17) for c in fill)
        border = p["gold"] if accent or mouse_over else (76, 77, 91)
        pygame.draw.rect(self.screen, (0, 0, 0, 70), rect.move(0, 4), border_radius=10)
        pygame.draw.rect(self.screen, fill, rect, border_radius=10)
        pygame.draw.rect(self.screen, border, rect, width=1, border_radius=10)
        color = p["ink"] if accent else (p["ivory"] if enabled else p["muted"])
        font = self.fonts["small"] if small else self.fonts["body"]
        self.draw_text(label, font, color, rect.centerx, rect.centery, center=True)

    def draw_text(self, value, font, color, x, y, *, center=False, right=False):
        surface = font.render(str(value), True, color)
        rect = surface.get_rect()
        if center:
            rect.center = (int(x), int(y))
        elif right:
            rect.topright = (int(x), int(y))
        else:
            rect.topleft = (int(x), int(y))
        self.screen.blit(surface, rect)
        return rect

    def panel(self, rect, fill=None, radius=16, border=True):
        p = self.p
        rect = pygame.Rect(rect)
        pygame.draw.rect(self.screen, (0, 0, 0), rect.move(0, 7), border_radius=radius)
        pygame.draw.rect(self.screen, fill or p["panel"], rect, border_radius=radius)
        if border:
            pygame.draw.rect(self.screen, (75, 72, 81), rect, width=1, border_radius=radius)

    def draw_background(self):
        p = self.p
        for y in range(HEIGHT):
            t = y / HEIGHT
            color = tuple(int(p["bg"][i] * (1 - t * 0.28) + p["panel"][i] * t * 0.28)
                          for i in range(3))
            pygame.draw.line(self.screen, color, (0, y), (WIDTH, y))
        # Restrained gold corner ornaments give the screen a courtly frame.
        gold = (*p["gold"], 90)
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for x, direction in ((24, 1), (WIDTH - 24, -1)):
            pygame.draw.line(overlay, gold, (x, 22), (x + 32 * direction, 22), 2)
            pygame.draw.line(overlay, gold, (x, 22), (x, 54), 2)
            pygame.draw.circle(overlay, gold, (x + 32 * direction, 22), 3)
        self.screen.blit(overlay, (0, 0))

    def draw_brand(self, subtitle=None):
        p = self.p
        self.draw_text("♜", self.fonts["piece_small"], p["gold"], 50, 38)
        self.draw_text("THE KING'S TABLE", self.fonts["medium"], p["ivory"], 84, 37)
        self.draw_text("ROYAL CHESS  ·  A GAME OF PATIENCE", self.fonts["tiny"], p["muted"], 86, 70)
        if subtitle:
            self.draw_text(subtitle.upper(), self.fonts["small"], p["gold"], WIDTH - 54, 48, right=True)

    def draw_menu(self):
        self.buttons.clear()
        self.draw_background()
        self.draw_brand("Welcome")
        p = self.p
        card = pygame.Rect(150, 142, 1020, 650)
        self.panel(card, fill=p["panel"])
        self.draw_text("WELCOME TO CHESS", self.fonts["hero"], p["ivory"], 660, 245, center=True)
        self.draw_text("Take your seat at the royal board.", self.fonts["body"], p["muted"], 660, 299, center=True)
        # Decorative board motif.
        mini_x, mini_y, mini = 292, 370, 208
        for row in range(8):
            for col in range(8):
                color = p["light"] if (row + col) % 2 == 0 else p["dark"]
                pygame.draw.rect(self.screen, color,
                                 (mini_x + col * 26, mini_y + row * 26, 26, 26))
        self.draw_text("♜", self.fonts["piece_menu"], p["ink"], mini_x + 13, mini_y + 13, center=True)
        self.draw_text("♞", self.fonts["piece_menu"], p["ink"], mini_x + 65, mini_y + 13, center=True)
        self.draw_text("♛", self.fonts["piece_menu"], p["ink"], mini_x + 117, mini_y + 13, center=True)
        self.draw_text("♙", self.fonts["piece_menu"], p["ivory"], mini_x + 117, mini_y + 143, center=True)
        self.draw_text("♘", self.fonts["piece_menu"], p["ivory"], mini_x + 169, mini_y + 169, center=True)
        self.draw_text("A classic game, brought to life", self.fonts["medium"], p["gold"],
                       mini_x + 104, mini_y + 254, center=True)
        right_x, right_w = 660, 390
        self.add_button("local", (right_x, 386, right_w, 58), "Two Players · Same Board",
                        lambda: self.start_game("local"), accent=True)
        self.add_button("computer", (right_x, 460, right_w, 58), "Play the Computer",
                        lambda: self.scene_set("difficulty"))
        self.add_button("help", (right_x, 534, 190, 48), "How to Play",
                        lambda: self.scene_set("help"), small=True)
        self.add_button("theme", (right_x + 200, 534, 190, 48), f"Style: {p['name']}",
                        self.cycle_theme, small=True)
        self.add_button("settings", (right_x, 594, right_w, 48), "Sound & Display Settings",
                        lambda: self.scene_set("settings"), small=True)
        self.draw_text("Legal chess moves  ·  Move animation  ·  Undo  ·  Captures  ·  Promotion",
                       self.fonts["small"], p["muted"], 660, 684, center=True)
        self.draw_text("Designed as a learning project in Python", self.fonts["tiny"],
                       p["muted"], 660, 724, center=True)

    def draw_difficulty(self):
        self.buttons.clear()
        self.draw_background()
        self.draw_brand("Choose your opponent")
        p = self.p
        self.panel((260, 150, 800, 620))
        self.draw_text("Choose a difficulty", self.fonts["title"], p["ivory"], 660, 218, center=True)
        self.draw_text("You will play as White. The computer plays Black.", self.fonts["body"],
                       p["muted"], 660, 265, center=True)
        for i, (name, description, _depth, _nodes) in enumerate(LEVELS):
            y = 320 + i * 84
            rect = pygame.Rect(370, y, 580, 66)
            self.buttons[f"level{i}"] = (rect, lambda i=i: self.start_game("computer", i), True)
            hover = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(self.screen, p["panel2"], rect, border_radius=12)
            pygame.draw.rect(self.screen, p["gold"] if hover else (76, 77, 91), rect,
                             width=1, border_radius=12)
            self.draw_text(name, self.fonts["medium"], p["ivory"], 396, y + 10)
            self.draw_text(description, self.fonts["small"], p["muted"], 398, y + 39)
            self.draw_text(f"{i + 1}  ›", self.fonts["medium"], p["gold"], 916, y + 20, right=True)
        self.add_button("back", (540, 680, 240, 48), "Back to Welcome",
                        lambda: self.scene_set("menu"), small=True)

    def draw_help(self):
        self.buttons.clear()
        self.draw_background()
        self.draw_brand("Quick guide")
        p = self.p
        self.panel((215, 150, 890, 620))
        self.draw_text("How to play", self.fonts["title"], p["ivory"], 660, 220, center=True)
        lines = [
            ("1", "Click one of your pieces. Its legal destinations glow."),
            ("2", "Click a glowing square to make the move."),
            ("3", "When a pawn reaches the far edge, choose what it becomes."),
            ("4", "Use Undo to take back a move. In computer games it takes back a pair."),
            ("5", "Flip Board changes the view. Claim Draw checks whether a draw is available."),
        ]
        for i, (number, line) in enumerate(lines):
            y = 302 + i * 65
            pygame.draw.circle(self.screen, p["gold"], (292, y + 11), 18)
            self.draw_text(number, self.fonts["small"], p["ink"], 292, y + 11, center=True)
            self.draw_text(line, self.fonts["body"], p["ivory"], 326, y)
        self.add_button("back", (540, 690, 240, 48), "Back to Welcome",
                        lambda: self.scene_set("menu"), small=True)

    def draw_slider(self, name, label, value, x, y, width=430):
        p = self.p
        self.draw_text(label, self.fonts["body"], p["ivory"], x, y - 33)
        self.draw_text(f"{int(value * 100)}%", self.fonts["small"], p["gold"],
                       x + width, y - 32, right=True)
        track = pygame.Rect(x, y, width, 12)
        pygame.draw.rect(self.screen, p["panel2"], track, border_radius=6)
        fill = pygame.Rect(x, y, int(width * value), 12)
        pygame.draw.rect(self.screen, p["gold"], fill, border_radius=6)
        knob_x = int(x + width * value)
        pygame.draw.circle(self.screen, p["ivory"], (knob_x, y + 6), 11)
        pygame.draw.circle(self.screen, p["gold"], (knob_x, y + 6), 11, width=2)
        self.slider_rects.append((pygame.Rect(x - 10, y - 14, width + 20, 40), name))

    def draw_settings(self):
        self.buttons.clear()
        self.slider_rects = []
        self.draw_background()
        self.draw_brand("Settings")
        p = self.p
        self.panel((260, 150, 800, 620))
        self.draw_text("Sound & display", self.fonts["title"], p["ivory"], 660, 218, center=True)
        self.draw_text("Adjust the game to your taste. Your choices are saved on this PC.",
                       self.fonts["small"], p["muted"], 660, 265, center=True)
        self.draw_slider("music_volume", "Background music", self.sound.music_volume, 395, 356)
        self.add_button("music_toggle", (850, 330, 126, 46),
                        "On" if self.sound.music_enabled else "Muted",
                        self.toggle_music, small=True,
                        accent=self.sound.music_enabled)
        self.draw_slider("effects_volume", "Sound effects", self.sound.effects_volume, 395, 466)
        self.add_button("effects_toggle", (850, 440, 126, 46),
                        "On" if self.sound.effects_enabled else "Muted",
                        self.toggle_effects, small=True,
                        accent=self.sound.effects_enabled)
        style = FONT_STYLES[self.font_style_index][0]
        self.draw_text("Interface font", self.fonts["body"], p["ivory"], 395, 544)
        self.add_button("font", (690, 530, 286, 48), f"{style}  ·  Change",
                        self.cycle_font, small=True)
        if not self.sound.available:
            self.draw_text("Audio is unavailable on this computer; the game will still play.",
                           self.fonts["tiny"], p["muted"], 660, 625, center=True)
        self.add_button("back", (540, 690, 240, 48), "Back to Welcome",
                        lambda: self.scene_set("menu"), small=True)

    def set_slider_from_point(self, point):
        for rect, name in self.slider_rects:
            if rect.collidepoint(point):
                value = clamp((point[0] - rect.left - 10) / (rect.width - 20), 0, 1)
                if name == "music_volume":
                    self.sound.set_music_volume(value)
                else:
                    self.sound.set_effects_volume(value)
                return True
        return False

    def toggle_music(self):
        self.sound.toggle_music()
        self.save_preferences()

    def toggle_effects(self):
        self.sound.toggle_effects()
        self.save_preferences()

    def scene_set(self, scene):
        self.scene = scene

    def return_to_menu(self):
        self.game_token += 1
        self.thinking = False
        self.scene = "menu"

    def cycle_theme(self):
        self.palette_index = (self.palette_index + 1) % len(PALETTES)
        self.save_preferences()

    def start_game(self, mode, level=0):
        self.game_token += 1
        self.board = chess.Board()
        self.mode = mode
        self.level = level
        self.scene = "game"
        self.flipped = False
        self.selected = None
        self.legal_targets = []
        self.last_move = None
        self.move_sans = []
        self.captured_by = {chess.WHITE: [], chess.BLACK: []}
        self.animation = None
        self.particles = []
        self.thinking = False
        self.resigned_by = None
        self.draw_claimed = False
        self.promotion_moves = None
        self.started_at = time.time()
        self.say("White to move")

    def square_rect(self, square):
        file_index = chess.square_file(square)
        rank_index = chess.square_rank(square)
        if self.flipped:
            col, row = 7 - file_index, rank_index
        else:
            col, row = file_index, 7 - rank_index
        return pygame.Rect(BOARD_X + col * CELL, BOARD_Y + row * CELL, CELL, CELL)

    def square_at(self, point):
        x, y = point
        if not pygame.Rect(BOARD_X, BOARD_Y, BOARD_SIZE, BOARD_SIZE).collidepoint(x, y):
            return None
        col = (x - BOARD_X) // CELL
        row = (y - BOARD_Y) // CELL
        if self.flipped:
            file_index, rank_index = 7 - col, row
        else:
            file_index, rank_index = col, 7 - row
        return chess.square(file_index, rank_index)

    def draw_piece(self, piece, rect, *, center=None, size=None):
        p = self.p
        glyph = (WHITE_GLYPHS if piece.color else BLACK_GLYPHS)[piece.piece_type]
        font = self.fonts["piece"] if size is None else self.fonts["piece_small"]
        if size is not None:
            font = pygame.font.SysFont("Segoe UI Symbol", size)
        face = p["ivory"] if piece.color else p["ink"]
        outline = p["ink"] if piece.color else (225, 209, 165)
        glyph_surface = font.render(glyph, True, face)
        if center is None:
            center = rect.center
        glyph_rect = glyph_surface.get_rect(center=center)
        # Slight offset shadow plus an outline keeps pieces legible on either square color.
        shadow = font.render(glyph, True, (0, 0, 0))
        self.screen.blit(shadow, glyph_rect.move(1, 4))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            edge = font.render(glyph, True, outline)
            self.screen.blit(edge, glyph_rect.move(dx, dy))
        self.screen.blit(glyph_surface, glyph_rect)

    def draw_board(self):
        p = self.p
        outer = pygame.Rect(BOARD_X - 12, BOARD_Y - 12, BOARD_SIZE + 24, BOARD_SIZE + 24)
        pygame.draw.rect(self.screen, (0, 0, 0), outer.move(0, 7), border_radius=10)
        pygame.draw.rect(self.screen, p["gold"], outer, border_radius=10)
        pygame.draw.rect(self.screen, p["panel"],
                         (BOARD_X - 5, BOARD_Y - 5, BOARD_SIZE + 10, BOARD_SIZE + 10),
                         border_radius=6)
        for row in range(8):
            for col in range(8):
                rect = pygame.Rect(BOARD_X + col * CELL, BOARD_Y + row * CELL, CELL, CELL)
                color = p["light"] if (row + col) % 2 == 0 else p["dark"]
                pygame.draw.rect(self.screen, color, rect)

        if self.last_move:
            for sq in (self.last_move.from_square, self.last_move.to_square):
                overlay = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
                overlay.fill((*p["gold"], 78))
                self.screen.blit(overlay, self.square_rect(sq).topleft)
        if self.board.is_check():
            king_sq = self.board.king(self.board.turn)
            if king_sq is not None:
                rect = self.square_rect(king_sq)
                layer = pygame.Surface((CELL, CELL), pygame.SRCALPHA)
                layer.fill((*p["red"], 112))
                self.screen.blit(layer, rect.topleft)

        if self.selected is not None:
            rect = self.square_rect(self.selected)
            pygame.draw.rect(self.screen, p["gold"], rect, width=4)
            for target in self.legal_targets:
                target_rect = self.square_rect(target)
                if self.board.piece_at(target):
                    pygame.draw.circle(self.screen, (*p["gold"],), target_rect.center,
                                       CELL // 2 - 6, width=4)
                else:
                    pygame.draw.circle(self.screen, (36, 35, 34), target_rect.center, 9)

        animation_square = self.animation["move"].to_square if self.animation else None
        for square, piece in self.board.piece_map().items():
            if animation_square == square:
                continue
            rect = self.square_rect(square)
            self.draw_piece(piece, rect)
        if self.animation:
            data = self.animation
            source = self.square_rect(data["move"].from_square).center
            destination = self.square_rect(data["move"].to_square).center
            t = ease_out(data["elapsed"] / data["duration"])
            center = (source[0] + (destination[0] - source[0]) * t,
                      source[1] + (destination[1] - source[1]) * t)
            self.draw_piece(data["piece"], pygame.Rect(0, 0, CELL, CELL), center=center)

        for i in range(8):
            if self.flipped:
                file_label, rank_label = "hgfedcba"[i], str(i + 1)
            else:
                file_label, rank_label = "abcdefgh"[i], str(8 - i)
            self.draw_text(file_label, self.fonts["coordinate"], p["gold"],
                           BOARD_X + i * CELL + CELL // 2, BOARD_Y + BOARD_SIZE + 18, center=True)
            self.draw_text(rank_label, self.fonts["coordinate"], p["gold"],
                           BOARD_X - 18, BOARD_Y + i * CELL + CELL // 2, center=True)

    def game_status(self):
        if self.resigned_by is not None:
            winner = "Black" if self.resigned_by == "White" else "White"
            return f"{self.resigned_by} resigned · {winner} wins"
        if self.draw_claimed:
            return "Draw claimed"
        if self.board.is_checkmate():
            winner = "White" if self.board.turn == chess.BLACK else "Black"
            return f"Checkmate · {winner} wins"
        if self.board.is_stalemate():
            return "Draw · Stalemate"
        if self.board.is_insufficient_material():
            return "Draw · Insufficient material"
        if self.board.can_claim_threefold_repetition() or self.board.can_claim_fifty_moves():
            return "Draw may be claimed"
        if self.board.is_check():
            return ("White" if self.board.turn else "Black") + " is in check"
        if self.mode == "computer" and self.board.turn == chess.BLACK:
            return "Computer is thinking…" if self.thinking else "Computer to move"
        return ("White" if self.board.turn else "Black") + " to move"

    def elapsed_label(self):
        seconds = int(time.time() - self.started_at)
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    def draw_game_panel(self):
        p = self.p
        self.panel((PANEL_X, PANEL_Y, PANEL_W, 710))
        mode_text = "TWO PLAYERS" if self.mode == "local" else f"VS COMPUTER · {LEVELS[self.level][0].upper()}"
        self.draw_text(mode_text, self.fonts["tiny"], p["gold"], PANEL_X + 26, PANEL_Y + 22)
        self.draw_text(self.game_status(), self.fonts["medium"], p["ivory"],
                       PANEL_X + 26, PANEL_Y + 52)
        self.draw_text(f"Elapsed {self.elapsed_label()}", self.fonts["small"], p["muted"],
                       PANEL_X + PANEL_W - 26, PANEL_Y + 60, right=True)
        pygame.draw.line(self.screen, (74, 73, 82), (PANEL_X + 24, PANEL_Y + 99),
                         (PANEL_X + PANEL_W - 24, PANEL_Y + 99), 1)

        # Captured pieces, grouped by the side that captured them.
        self.draw_text("CAPTURED BY WHITE", self.fonts["tiny"], p["muted"], PANEL_X + 27,
                       PANEL_Y + 119)
        self.draw_captured(chess.WHITE, PANEL_X + 192, PANEL_Y + 109)
        self.draw_text("CAPTURED BY BLACK", self.fonts["tiny"], p["muted"], PANEL_X + 27,
                       PANEL_Y + 158)
        self.draw_captured(chess.BLACK, PANEL_X + 192, PANEL_Y + 148)

        pygame.draw.line(self.screen, (74, 73, 82), (PANEL_X + 24, PANEL_Y + 188),
                         (PANEL_X + PANEL_W - 24, PANEL_Y + 188), 1)
        self.draw_text("MOVE RECORD", self.fonts["tiny"], p["gold"], PANEL_X + 27,
                       PANEL_Y + 205)
        self.draw_text("WHITE", self.fonts["tiny"], p["muted"], PANEL_X + 66, PANEL_Y + 235)
        self.draw_text("BLACK", self.fonts["tiny"], p["muted"], PANEL_X + 282, PANEL_Y + 235)
        start = max(0, len(self.move_sans) - 8)
        visible = self.move_sans[start:]
        for row, move_index in enumerate(range(start, len(self.move_sans), 2)):
            y = PANEL_Y + 263 + row * 33
            self.draw_text(f"{move_index // 2 + 1}.", self.fonts["small"], p["muted"],
                           PANEL_X + 28, y)
            self.draw_text(self.move_sans[move_index], self.fonts["body"], p["ivory"],
                           PANEL_X + 66, y)
            if move_index + 1 < len(self.move_sans):
                self.draw_text(self.move_sans[move_index + 1], self.fonts["body"], p["ivory"],
                               PANEL_X + 282, y)
        if not visible:
            self.draw_text("The first move awaits.", self.fonts["small"], p["muted"],
                           PANEL_X + 66, PANEL_Y + 268)

        # Short status ribbon.
        ribbon = pygame.Rect(PANEL_X + 24, PANEL_Y + 538, PANEL_W - 48, 42)
        pygame.draw.rect(self.screen, p["panel2"], ribbon, border_radius=8)
        status = self.notice if time.time() < self.notice_until else self.game_status()
        self.draw_text(status, self.fonts["small"], p["ivory"], ribbon.centerx, ribbon.centery,
                       center=True)

        y = PANEL_Y + 598
        self.add_button("undo", (PANEL_X + 24, y, 108, 48), "Undo", self.undo, small=True)
        self.add_button("flip", (PANEL_X + 144, y, 108, 48), "Flip Board",
                        self.flip_board, small=True)
        self.add_button("new", (PANEL_X + 264, y, 108, 48), "New Game",
                        lambda: self.start_game(self.mode, self.level), small=True)
        self.add_button("menu", (PANEL_X + 384, y, 122, 48), "Main Menu",
                        self.return_to_menu, small=True)
        y2 = PANEL_Y + 656
        self.add_button("claim", (PANEL_X + 24, y2, 228, 42), "Claim Draw",
                        self.claim_draw, small=True, enabled=self.board.can_claim_draw()
                        and not self.draw_claimed and self.resigned_by is None)
        self.add_button("resign", (PANEL_X + 264, y2, 242, 42), "Resign",
                        self.resign, small=True,
                        enabled=not self.board.is_game_over() and not self.thinking
                        and self.resigned_by is None and not self.draw_claimed)

    def draw_captured(self, color, x, y):
        for index, piece_type in enumerate(self.captured_by[color][:10]):
            piece = chess.Piece(piece_type, color=not color)
            rect = pygame.Rect(x + index * 28, y, 28, 34)
            self.draw_piece(piece, rect, size=29)

    def draw_promotion(self):
        if not self.promotion_moves:
            return
        p = self.p
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        self.screen.blit(shade, (0, 0))
        box = pygame.Rect(BOARD_X + 90, BOARD_Y + 230, 460, 180)
        self.panel(box, fill=p["panel"])
        self.draw_text("Choose your promotion", self.fonts["medium"], p["ivory"],
                       box.centerx, box.y + 34, center=True)
        self.promotion_rects = []
        for index, piece_type in enumerate((chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)):
            rect = pygame.Rect(box.x + 32 + index * 102, box.y + 68, 76, 84)
            self.promotion_rects.append((rect, piece_type))
            pygame.draw.rect(self.screen, p["panel2"], rect, border_radius=10)
            pygame.draw.rect(self.screen, p["gold"], rect, width=1, border_radius=10)
            self.draw_piece(chess.Piece(piece_type, self.board.turn), rect, size=54)
            self.draw_text("QRBN"[index], self.fonts["tiny"], p["muted"], rect.centerx,
                           rect.bottom - 10, center=True)

    def make_move(self, move):
        if move not in self.board.legal_moves:
            return
        mover = self.board.piece_at(move.from_square)
        if mover is None:
            return
        san = self.board.san(move)
        captured = self.board.piece_at(move.to_square)
        if self.board.is_en_passant(move):
            captured = chess.Piece(chess.PAWN, not mover.color)
        if captured:
            self.captured_by[mover.color].append(captured.piece_type)
            self.spawn_capture_spark(self.square_rect(move.to_square).center)
        self.move_sans.append(san)
        self.board.push(move)
        self.last_move = move
        self.selected = None
        self.legal_targets = []
        self.animation = {"move": move, "piece": mover, "elapsed": 0.0, "duration": 0.22}
        if self.board.is_checkmate():
            self.sound.play("mate")
            self.say("Checkmate! " + ("White" if not self.board.turn else "Black") + " wins", 8)
        elif self.board.is_check():
            self.sound.play("check")
            self.say("Check!", 2.4)
        elif self.board.is_game_over():
            self.sound.play("mate")
            self.say("The game is a draw.", 7)
        else:
            self.sound.play("capture" if captured else "move")
            self.say(("White" if self.board.turn else "Black") + " to move", 2.0)
        if self.mode == "computer" and self.board.turn == chess.BLACK and not self.board.is_game_over():
            self.start_ai()

    def start_ai(self):
        if self.thinking:
            return
        self.thinking = True
        token = self.game_token
        board_copy = self.board.copy()
        name, _desc, depth, node_limit = LEVELS[self.level]
        thread = threading.Thread(target=self.ai_worker,
                                  args=(board_copy, depth, node_limit, token), daemon=True)
        thread.start()

    def ai_worker(self, board, depth, node_limit, token):
        try:
            move = choose_ai_move(board, depth, node_limit)
            self.ai_queue.put((token, move, None))
        except Exception as error:
            self.ai_queue.put((token, None, str(error)))

    def poll_ai(self):
        try:
            while True:
                token, move, error = self.ai_queue.get_nowait()
                if token != self.game_token:
                    continue
                self.thinking = False
                if error:
                    self.say("Computer could not choose a move.", 4)
                elif move in self.board.legal_moves:
                    self.make_move(move)
        except queue.Empty:
            pass

    def undo(self):
        if self.thinking:
            self.say("Wait for the computer's move before undoing.")
            return
        if not self.board.move_stack:
            self.say("There are no moves to undo.")
            return
        count = 2 if self.mode == "computer" and len(self.board.move_stack) >= 2 else 1
        for _ in range(count):
            if self.board.move_stack:
                self.board.pop()
        self.resigned_by = None
        self.draw_claimed = False
        self.rebuild_history()
        self.animation = None
        self.selected = None
        self.say("Move taken back.")

    def rebuild_history(self):
        saved_moves = list(self.board.move_stack)
        fresh = chess.Board()
        self.move_sans = []
        self.captured_by = {chess.WHITE: [], chess.BLACK: []}
        for move in saved_moves:
            mover = fresh.piece_at(move.from_square)
            if mover is None:
                break
            self.move_sans.append(fresh.san(move))
            captured = fresh.piece_at(move.to_square)
            if fresh.is_en_passant(move):
                captured = chess.Piece(chess.PAWN, not mover.color)
            if captured:
                self.captured_by[mover.color].append(captured.piece_type)
            fresh.push(move)
        self.board = fresh
        self.last_move = self.board.move_stack[-1] if self.board.move_stack else None

    def flip_board(self):
        self.flipped = not self.flipped

    def claim_draw(self):
        if self.board.can_claim_draw():
            self.draw_claimed = True
            self.say("Draw claimed.", 8)
        else:
            self.say("A draw cannot be claimed yet.")

    def resign(self):
        self.resigned_by = "White" if self.board.turn == chess.WHITE else "Black"
        if self.mode == "computer":
            self.resigned_by = "White"
        self.say(self.game_status(), 8)

    def spawn_capture_spark(self, position):
        for _ in range(14):
            angle = random.random() * math.tau
            speed = random.uniform(45, 155)
            self.particles.append({"x": float(position[0]), "y": float(position[1]),
                                   "vx": math.cos(angle) * speed,
                                   "vy": math.sin(angle) * speed,
                                   "life": random.uniform(0.28, 0.55),
                                   "max_life": 0.55, "radius": random.randint(2, 4)})

    def update(self, dt):
        if self.animation:
            self.animation["elapsed"] += dt
            if self.animation["elapsed"] >= self.animation["duration"]:
                self.animation = None
        for particle in self.particles[:]:
            particle["life"] -= dt
            particle["x"] += particle["vx"] * dt
            particle["y"] += particle["vy"] * dt
            particle["vy"] += 95 * dt
            if particle["life"] <= 0:
                self.particles.remove(particle)
        self.poll_ai()

    def draw_particles(self):
        for particle in self.particles:
            alpha = clamp(int(255 * particle["life"] / particle["max_life"]), 0, 255)
            dot = pygame.Surface((12, 12), pygame.SRCALPHA)
            pygame.draw.circle(dot, (*self.p["gold"], alpha), (6, 6), particle["radius"])
            self.screen.blit(dot, (int(particle["x"] - 6), int(particle["y"] - 6)))

    def handle_board_click(self, square):
        if (square is None or self.thinking or self.board.is_game_over()
                or self.resigned_by is not None or self.draw_claimed):
            return
        if self.mode == "computer" and self.board.turn == chess.BLACK:
            return
        piece = self.board.piece_at(square)
        if self.selected is None:
            if piece and piece.color == self.board.turn:
                self.sound.play("select")
                self.selected = square
                self.legal_targets = list({m.to_square for m in self.board.legal_moves
                                           if m.from_square == square})
            return
        if piece and piece.color == self.board.turn:
            self.sound.play("select")
            self.selected = square
            self.legal_targets = list({m.to_square for m in self.board.legal_moves
                                       if m.from_square == square})
            return
        options = [m for m in self.board.legal_moves
                   if m.from_square == self.selected and m.to_square == square]
        if not options:
            self.selected = None
            self.legal_targets = []
            return
        promotion_options = [m for m in options if m.promotion]
        if promotion_options:
            self.promotion_moves = promotion_options
        else:
            self.make_move(options[0])

    def handle_click(self, position):
        if self.scene == "game" and self.promotion_moves:
            for rect, piece_type in self.promotion_rects:
                if rect.collidepoint(position):
                    move = next((m for m in self.promotion_moves if m.promotion == piece_type), None)
                    self.promotion_moves = None
                    if move:
                        self.make_move(move)
                    return
            return
        for name, (rect, action, enabled) in list(self.buttons.items()):
            if enabled and rect.collidepoint(position):
                self.sound.play("click")
                action()
                return
        if self.scene == "settings" and self.set_slider_from_point(position):
            self.save_preferences()
            return
        if self.scene == "game":
            self.handle_board_click(self.square_at(position))

    def draw_game(self):
        self.buttons.clear()
        self.draw_background()
        self.draw_brand("The match")
        self.draw_board()
        self.draw_game_panel()
        self.draw_particles()
        self.draw_promotion()

    def run(self):
        running = True
        while running:
            dt = min(CLOCK.tick(FPS) / 1000.0, 0.05)
            self.update(dt)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.promotion_moves:
                            self.promotion_moves = None
                        else:
                            self.return_to_menu()
                    elif self.scene == "game" and event.key == pygame.K_f:
                        self.flip_board()
                elif event.type == pygame.MOUSEMOTION and self.scene == "settings":
                    if event.buttons[0] and self.set_slider_from_point(event.pos):
                        self.save_preferences()
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)

            if self.scene == "menu":
                self.draw_menu()
            elif self.scene == "difficulty":
                self.draw_difficulty()
            elif self.scene == "help":
                self.draw_help()
            elif self.scene == "settings":
                self.draw_settings()
            else:
                self.draw_game()
            pygame.display.flip()
        pygame.quit()


def move_order_score(board, move):
    score = 0
    victim = board.piece_at(move.to_square)
    attacker = board.piece_at(move.from_square)
    if board.is_en_passant(move):
        victim_value = PIECE_VALUE[chess.PAWN]
    else:
        victim_value = PIECE_VALUE[victim.piece_type] if victim else 0
    attacker_value = PIECE_VALUE[attacker.piece_type] if attacker else 0
    if victim_value:
        score += 10000 + victim_value * 10 - attacker_value
    if move.promotion:
        score += 8000 + PIECE_VALUE[move.promotion]
    if board.gives_check(move):
        score += 40
    return score


def evaluate_board(board):
    if board.is_checkmate():
        return -100000 if board.turn == chess.WHITE else 100000
    if board.is_stalemate() or board.is_insufficient_material() or board.can_claim_draw():
        return 0
    total = 0
    for square, piece in board.piece_map().items():
        value = PIECE_VALUE[piece.piece_type]
        file_index = chess.square_file(square)
        rank_index = chess.square_rank(square)
        center_bonus = int((3.5 - abs(3.5 - file_index) + 3.5 - abs(3.5 - rank_index)) * 3)
        if piece.piece_type in (chess.KNIGHT, chess.BISHOP):
            value += center_bonus
        elif piece.piece_type == chess.PAWN:
            advance = rank_index if piece.color == chess.WHITE else 7 - rank_index
            value += advance * 5 + center_bonus // 2
        total += value if piece.color == chess.WHITE else -value
    return total


def minimax(board, depth, alpha, beta, nodes, node_limit):
    nodes[0] += 1
    if depth <= 0 or nodes[0] >= node_limit or board.is_game_over(claim_draw=True):
        return evaluate_board(board)
    moves = sorted(list(board.legal_moves), key=lambda move: move_order_score(board, move),
                   reverse=True)
    if board.turn == chess.WHITE:
        best = -math.inf
        for move in moves:
            board.push(move)
            value = minimax(board, depth - 1, alpha, beta, nodes, node_limit)
            board.pop()
            best = max(best, value)
            alpha = max(alpha, best)
            if beta <= alpha or nodes[0] >= node_limit:
                break
        return best
    best = math.inf
    for move in moves:
        board.push(move)
        value = minimax(board, depth - 1, alpha, beta, nodes, node_limit)
        board.pop()
        best = min(best, value)
        beta = min(beta, best)
        if beta <= alpha or nodes[0] >= node_limit:
            break
    return best


def choose_ai_move(board, depth, node_limit):
    legal = list(board.legal_moves)
    if not legal:
        return None
    legal.sort(key=lambda move: move_order_score(board, move), reverse=True)
    best_move = legal[0]
    best_score = math.inf if board.turn == chess.BLACK else -math.inf
    alpha, beta = -math.inf, math.inf
    nodes = [0]
    for move in legal:
        board.push(move)
        score = minimax(board, depth - 1, alpha, beta, nodes, node_limit)
        board.pop()
        if board.turn == chess.BLACK and score < best_score:
            best_score, best_move = score, move
        elif board.turn == chess.WHITE and score > best_score:
            best_score, best_move = score, move
        if board.turn == chess.BLACK:
            beta = min(beta, best_score)
        else:
            alpha = max(alpha, best_score)
        if nodes[0] >= node_limit:
            break
    return best_move


if __name__ == "__main__":
    RoyalChess().run()
