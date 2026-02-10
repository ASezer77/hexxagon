"""Hexxagon — desktop game (pygame) with animations, AI levels, undo, history, save/load"""

import math
import sys
import json
import os
import array
import pygame
from game import HexBoard, PLAYER1, PLAYER2, EMPTY, BOARD_SIZE
from ai import choose_move, EASY, MEDIUM, HARD, DIFFICULTY_NAMES

# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------
BOARD_AREA_W = 820
PANEL_W = 230
WINDOW_W = BOARD_AREA_W + PANEL_W
WINDOW_H = 850
HEX_SIZE = 34

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
COL_BG = (245, 243, 238)
COL_PANEL_BG = (235, 232, 225)
COL_CELL_FILL = (58, 43, 32)
COL_CELL_BORDER = (110, 90, 70)
COL_CELL_HOVER = (78, 63, 50)
COL_PLAYER1 = (255, 150, 0)
COL_PLAYER1_HI = (255, 190, 80)
COL_PLAYER1_DK = (200, 115, 0)
COL_PLAYER2 = (90, 100, 112)
COL_PLAYER2_HI = (130, 140, 155)
COL_PLAYER2_DK = (60, 68, 80)
COL_SELECT = (255, 215, 0)
COL_MOVE = (68, 220, 68)
COL_JUMP = (230, 200, 50)
COL_LAST_SRC = (60, 100, 60)
COL_LAST_DST = (70, 130, 70)
COL_TEXT = (50, 50, 50)
COL_TEXT_DIM = (140, 135, 125)
COL_BTN = (74, 55, 40)
COL_BTN_HOVER = (100, 80, 60)
COL_BTN_TEXT = (255, 255, 255)
COL_BTN_DISABLED = (160, 155, 145)
COL_PROGRESS_P1 = (255, 160, 30)
COL_PROGRESS_P2 = (100, 112, 128)
COL_PROGRESS_EMPTY = (200, 195, 185)
COL_CAPTURE_RING = (255, 255, 255)
COL_HIST_BG = (225, 222, 215)
COL_HIST_ITEM = (250, 248, 244)
COL_DIFF_ACTIVE = (74, 55, 40)
COL_DIFF_INACTIVE = (190, 185, 175)

FPS = 60
AI_DELAY_MS = 350
ANIM_MOVE_MS = 350
ANIM_CAPTURE_MS = 350
ARC_HEIGHT = 24        # peak elevation in pixels during move
BALL_ROTATIONS = 2.0   # full rotations during one move animation
BALL_COLORS = {
    PLAYER1: (COL_PLAYER1, COL_PLAYER1_HI, COL_PLAYER1_DK),
    PLAYER2: (COL_PLAYER2, COL_PLAYER2_HI, COL_PLAYER2_DK),
}

SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "savegame.json")

SQRT3 = math.sqrt(3)


# ---------------------------------------------------------------------------
# Sound generation (no external files needed)
# ---------------------------------------------------------------------------
def _make_tone(freq: float, duration_ms: int, volume: float = 0.15) -> pygame.mixer.Sound:
    sample_rate = 22050
    n = int(sample_rate * duration_ms / 1000)
    buf = array.array("h", [0] * n)
    max_val = 32767
    for i in range(n):
        t = i / sample_rate
        env = min(i / (sample_rate * 0.008 + 1), 1.0,
                  (n - i) / (sample_rate * 0.015 + 1))
        buf[i] = int(max_val * volume * env * math.sin(2 * math.pi * freq * t))
    return pygame.mixer.Sound(buffer=buf)


def _make_click_sound() -> pygame.mixer.Sound:
    return _make_tone(800, 50, 0.10)


def _make_place_sound() -> pygame.mixer.Sound:
    return _make_tone(520, 90, 0.12)


def _make_capture_sound() -> pygame.mixer.Sound:
    return _make_tone(380, 150, 0.12)


def _make_win_sound() -> pygame.mixer.Sound:
    sample_rate = 22050
    notes = [523, 659, 784, 1047]  # C5 E5 G5 C6
    total = 0
    parts = []
    for freq in notes:
        dur = int(sample_rate * 0.15)
        buf = array.array("h", [0] * dur)
        for i in range(dur):
            t = i / sample_rate
            env = min(i / 200.0, 1.0, (dur - i) / 800.0)
            buf[i] = int(32767 * 0.12 * env * math.sin(2 * math.pi * freq * t))
        parts.append(buf)
        total += dur
    combined = array.array("h", [0] * total)
    offset = 0
    for p in parts:
        for i, v in enumerate(p):
            combined[offset + i] = v
        offset += len(p)
    return pygame.mixer.Sound(buffer=combined)


def _make_lose_sound() -> pygame.mixer.Sound:
    sample_rate = 22050
    notes = [392, 349, 330, 262]  # G4 F4 E4 C4
    total = 0
    parts = []
    for freq in notes:
        dur = int(sample_rate * 0.18)
        buf = array.array("h", [0] * dur)
        for i in range(dur):
            t = i / sample_rate
            env = min(i / 200.0, 1.0, (dur - i) / 1000.0)
            buf[i] = int(32767 * 0.12 * env * math.sin(2 * math.pi * freq * t))
        parts.append(buf)
        total += dur
    combined = array.array("h", [0] * total)
    offset = 0
    for p in parts:
        for i, v in enumerate(p):
            combined[offset + i] = v
        offset += len(p)
    return pygame.mixer.Sound(buffer=combined)


# ---------------------------------------------------------------------------
# Hex geometry
# ---------------------------------------------------------------------------
def hex_to_pixel(q: int, r: int, cx: float, cy: float) -> tuple[float, float]:
    x = cx + HEX_SIZE * (SQRT3 * q + SQRT3 / 2 * r)
    y = cy + HEX_SIZE * (1.5 * r)
    return x, y


def hex_corners(cx: float, cy: float) -> list[tuple[float, float]]:
    return [(cx + HEX_SIZE * math.cos(math.radians(60 * i + 30)),
             cy + HEX_SIZE * math.sin(math.radians(60 * i + 30)))
            for i in range(6)]


def point_in_hex(px: float, py: float, cx: float, cy: float) -> bool:
    dx, dy = px - cx, py - cy
    return dx * dx + dy * dy <= (HEX_SIZE * 0.92) ** 2


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease_out_quad(t: float) -> float:
    return 1 - (1 - t) * (1 - t)


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
class App:
    def __init__(self):
        pygame.init()
        pygame.mixer.init(22050, -16, 1, 512)
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        pygame.display.set_caption("Hexxagon")
        self.clock = pygame.time.Clock()

        self.font = pygame.font.SysFont("Segoe UI", 20)
        self.font_big = pygame.font.SysFont("Segoe UI", 28, bold=True)
        self.font_sm = pygame.font.SysFont("Segoe UI", 14)
        self.font_xs = pygame.font.SysFont("Segoe UI", 12)

        # Sounds
        self.snd_click = _make_click_sound()
        self.snd_place = _make_place_sound()
        self.snd_capture = _make_capture_sound()
        self.snd_win = _make_win_sound()
        self.snd_lose = _make_lose_sound()

        self.board = HexBoard()
        self.difficulty = EASY
        self.wins = {PLAYER1: 0, PLAYER2: 0, 0: 0}  # session win counter

        # Pre-compute pixel centres
        self.board_cx = BOARD_AREA_W // 2
        self.board_cy = WINDOW_H // 2 + 5
        self.cell_pixels: list[tuple[float, float]] = []
        for cell in self.board.cells:
            px, py = hex_to_pixel(cell.q, cell.r, self.board_cx, self.board_cy)
            self.cell_pixels.append((px, py))

        self._init_ball_cache()
        self.new_game()

        # UI rects (panel)
        px = BOARD_AREA_W + 15
        self.btn_new = pygame.Rect(px, WINDOW_H - 55, PANEL_W - 30, 36)
        self.btn_undo = pygame.Rect(px, WINDOW_H - 100, PANEL_W - 30, 36)
        self.btn_save = pygame.Rect(px, WINDOW_H - 145, (PANEL_W - 38) // 2, 36)
        self.btn_load = pygame.Rect(px + (PANEL_W - 38) // 2 + 8, WINDOW_H - 145, (PANEL_W - 38) // 2, 36)
        self.diff_btns: list[tuple[pygame.Rect, int]] = []
        for i, d in enumerate([EASY, MEDIUM, HARD]):
            bw = (PANEL_W - 30 - 8) // 3
            self.diff_btns.append((pygame.Rect(px + i * (bw + 4), 100, bw, 30), d))

        # History scroll
        self.hist_scroll = 0
        self.hist_rect = pygame.Rect(px, 250, PANEL_W - 30, WINDOW_H - 460)

    def new_game(self):
        self.board.initialize()
        self.current_player = PLAYER1
        self.selected: int | None = None
        self.legal = self.board.legal_moves(PLAYER1)
        self.highlighted: dict[int, str] = {}
        self.last_move: tuple[int, int] | None = None
        self.winner: int | None = None
        self.ai_pending = False
        self.ai_timer = 0
        self.hover_cell: int | None = None

        # Undo
        self.undo_stack: list[dict] = []

        # Move history: list of (player, type, from, to, captures_count)
        self.move_history: list[tuple[int, str, int, int, int]] = []
        self.hist_scroll = 0

        # Animation state
        self.anim_active = False
        self.anim_move_t = 0.0
        self.anim_from_px = (0.0, 0.0)
        self.anim_to_px = (0.0, 0.0)
        self.anim_player = PLAYER1
        self.anim_move_data: tuple | None = None  # (mt, fr, to) pending execution
        self.anim_phase = ""  # "move" or "capture"
        self.anim_capture_cells: list[int] = []
        self.anim_capture_t = 0.0
        self.end_sound_played = False

    def _save_undo(self):
        self.undo_stack.append({
            "state": self.board.get_state(),
            "player": self.current_player,
            "last_move": self.last_move,
            "history": list(self.move_history),
        })

    def undo(self):
        if len(self.undo_stack) < 2:
            return  # need at least 2 states to undo (player + AI)
        self.undo_stack.pop()  # AI move
        snap = self.undo_stack.pop()  # player move
        self.board.set_state(snap["state"])
        self.current_player = snap["player"]
        self.last_move = snap["last_move"]
        self.move_history = snap["history"]
        self.legal = self.board.legal_moves(self.current_player)
        self.selected = None
        self.highlighted.clear()
        self.winner = None
        self.anim_active = False

    # ------------------------------------------------------------------
    # Save / Load
    # ------------------------------------------------------------------
    def save_game(self):
        data = {
            "board": self.board.to_dict(),
            "current_player": self.current_player,
            "difficulty": self.difficulty,
            "move_history": self.move_history,
            "last_move": self.last_move,
            "wins": {str(k): v for k, v in self.wins.items()},
        }
        with open(SAVE_PATH, "w") as f:
            json.dump(data, f)

    def load_game(self):
        if not os.path.exists(SAVE_PATH):
            return
        with open(SAVE_PATH) as f:
            data = json.load(f)
        self.board.from_dict(data["board"])
        self.current_player = data["current_player"]
        self.difficulty = data.get("difficulty", EASY)
        self.move_history = [tuple(m) for m in data.get("move_history", [])]
        lm = data.get("last_move")
        self.last_move = tuple(lm) if lm else None
        for k, v in data.get("wins", {}).items():
            self.wins[int(k)] = v
        self.legal = self.board.legal_moves(self.current_player)
        self.selected = None
        self.highlighted.clear()
        self.winner = None
        self.anim_active = False
        self.undo_stack.clear()
        self.end_sound_played = False
        if self.current_player == PLAYER2:
            self.ai_pending = True
            self.ai_timer = pygame.time.get_ticks()

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------
    def draw(self):
        self.screen.fill(COL_BG)
        self._draw_board()
        self._draw_top_bar()
        self._draw_panel()
        pygame.display.flip()

    def _draw_board(self):
        anim_hide_dst = -1
        anim_hide_src = -1
        if self.anim_active and self.anim_phase == "move" and self.anim_move_data:
            _, fr, to = self.anim_move_data
            anim_hide_dst = to
            if self.anim_move_data[0] == "j":
                pass  # source already cleared

        for idx in range(BOARD_SIZE):
            cx, cy = self.cell_pixels[idx]
            corners = hex_corners(cx, cy)
            cell_val = self.board.cells[idx].value

            fill = COL_CELL_FILL
            border = COL_CELL_BORDER
            border_w = 1

            is_last_src = self.last_move is not None and idx == self.last_move[0]
            is_last_dst = self.last_move is not None and idx == self.last_move[1]
            is_hover = idx == self.hover_cell and not self.anim_active
            is_highlighted = idx in self.highlighted
            is_selected = idx == self.selected

            if is_last_src:
                fill = COL_LAST_SRC
                border = (80, 140, 80)
                border_w = 2
            if is_last_dst:
                fill = COL_LAST_DST
                border = (90, 160, 90)
                border_w = 2

            if is_hover and not is_highlighted and not is_selected:
                fill = COL_CELL_HOVER

            if is_highlighted:
                ht = self.highlighted[idx]
                if ht == "m":
                    fill = (35, 75, 35)
                    border = COL_MOVE
                    border_w = 3
                else:
                    fill = (75, 70, 25)
                    border = COL_JUMP
                    border_w = 3

            if is_selected:
                fill = (85, 75, 25)
                border = COL_SELECT
                border_w = 3

            pygame.draw.polygon(self.screen, fill, corners)
            pygame.draw.polygon(self.screen, border, corners, border_w)

            # Piece (skip if animating to this cell)
            if idx == anim_hide_dst:
                pass  # animated piece drawn separately
            elif cell_val == PLAYER1:
                self._draw_piece(cx, cy, PLAYER1)
            elif cell_val == PLAYER2:
                self._draw_piece(cx, cy, PLAYER2)

            # Capture animation ring
            if self.anim_active and self.anim_phase == "capture" and idx in self.anim_capture_cells:
                t = self.anim_capture_t
                radius = int(HEX_SIZE * 0.6 * (0.5 + 0.5 * t))
                alpha = int(200 * (1 - t))
                s = pygame.Surface((radius * 2 + 4, radius * 2 + 4), pygame.SRCALPHA)
                pygame.draw.circle(s, (*COL_CAPTURE_RING, alpha), (radius + 2, radius + 2), radius, 3)
                self.screen.blit(s, (cx - radius - 2, cy - radius - 2))

        # Draw animated moving piece with arc and rotation
        if self.anim_active and self.anim_phase == "move":
            raw_t = self.anim_move_t  # linear 0..1
            t = ease_out_quad(raw_t)  # eased for position
            ax = lerp(self.anim_from_px[0], self.anim_to_px[0], t)
            ay = lerp(self.anim_from_px[1], self.anim_to_px[1], t)
            # Parabolic arc (peak at midpoint)
            elevation = ARC_HEIGHT * 4.0 * raw_t * (1.0 - raw_t)
            # Rotation around horizontal axis in direction of movement
            rotation = raw_t * BALL_ROTATIONS * 2.0 * math.pi
            self._draw_piece(ax, ay, self.anim_player,
                             rotation=rotation, elevation=elevation)

    # ------------------------------------------------------------------
    # 3D ball rendering
    # ------------------------------------------------------------------
    def _init_ball_cache(self):
        """Pre-render static (rotation=0) ball surfaces for each player."""
        r = int(HEX_SIZE * 0.55)
        self._ball_r = r
        self._ball_surf = {}
        for player, (col, col_hi, col_dk) in BALL_COLORS.items():
            self._ball_surf[player] = self._render_ball(r, col, col_hi, col_dk, 0.0)

    def _render_ball(self, r: int, col: tuple, col_hi: tuple, col_dk: tuple,
                     rotation: float = 0.0) -> pygame.Surface:
        """Render a 3D sphere with optional rotation stripes onto a transparent surface."""
        size = r * 2 + 6
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size // 2

        # Dark rim
        pygame.draw.circle(surf, col_dk, (c, c), r)
        # Main body (offset toward light source = top-left)
        pygame.draw.circle(surf, col, (c - 1, c - 1), int(r * 0.93))
        # Lighter zone
        lighter = tuple(min(255, v + 30) for v in col)
        pygame.draw.circle(surf, lighter, (c - 2, c - 3), int(r * 0.68))
        # Bright core
        brightest = tuple(min(255, v + 55) for v in col)
        pygame.draw.circle(surf, brightest, (c - 3, c - 5), int(r * 0.40))

        # Rotation stripes (two bands 180 deg apart for sphere look)
        for band_offset in (0.0, math.pi):
            angle = rotation + band_offset
            band_y = r * 0.60 * math.sin(angle)
            band_vis = math.cos(angle)
            if abs(band_vis) < 0.10:
                continue
            band_h = max(1, int(r * 0.10 * abs(band_vis)))
            if abs(band_y) >= r - 2:
                continue
            half_w = int(math.sqrt(max(0, r * r - band_y * band_y))) - 2
            if half_w < 3:
                continue
            alpha = int(60 * abs(band_vis))
            bs = pygame.Surface((half_w * 2, band_h * 2 + 2), pygame.SRCALPHA)
            pygame.draw.ellipse(bs, (*col_dk, alpha), (0, 0, half_w * 2, band_h * 2 + 2))
            surf.blit(bs, (c - half_w, c + int(band_y) - band_h - 1))

        # Soft specular glow
        hl_r = int(r * 0.26)
        hl_x, hl_y = c - int(r * 0.26), c - int(r * 0.30)
        hl_s = pygame.Surface((hl_r * 2 + 2, hl_r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(hl_s, (255, 255, 255, 120), (hl_r + 1, hl_r + 1), hl_r)
        surf.blit(hl_s, (hl_x - hl_r - 1, hl_y - hl_r - 1))

        # Sharp specular dot
        dot_r = max(2, int(r * 0.10))
        dot_s = pygame.Surface((dot_r * 2 + 2, dot_r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(dot_s, (255, 255, 255, 200), (dot_r + 1, dot_r + 1), dot_r)
        surf.blit(dot_s, (hl_x - dot_r + 4, hl_y - dot_r + 4))

        return surf

    def _draw_piece(self, cx: float, cy: float, player: int,
                    rotation: float = 0.0, elevation: float = 0.0):
        r = self._ball_r
        draw_x, draw_y = int(cx), int(cy - elevation)

        # Shadow (stays on ground, shrinks with elevation)
        if elevation > 1:
            scale = max(0.4, 1.0 - elevation / 55)
            shadow_alpha = max(15, int(70 * scale))
            sr = int(r * scale)
            sh = max(3, int(r * 0.35 * scale))
            ss = pygame.Surface((sr * 2 + 4, sh * 2 + 4), pygame.SRCALPHA)
            pygame.draw.ellipse(ss, (0, 0, 0, shadow_alpha), (2, 2, sr * 2, sh * 2))
            self.screen.blit(ss, (int(cx) - sr - 2, int(cy) - sh))
        else:
            # Static shadow
            pygame.draw.circle(self.screen, (30, 25, 20), (draw_x + 2, draw_y + 2), r)

        # Ball surface
        if rotation == 0.0 and elevation == 0.0:
            surf = self._ball_surf[player]
        else:
            col, col_hi, col_dk = BALL_COLORS[player]
            surf = self._render_ball(r, col, col_hi, col_dk, rotation)

        half = surf.get_width() // 2
        self.screen.blit(surf, (draw_x - half, draw_y - half))

    def _draw_top_bar(self):
        s1 = self.board.scores[PLAYER1]
        s2 = self.board.scores[PLAYER2]
        total = s1 + s2 + sum(1 for c in self.board.cells if c.value == EMPTY)
        y = 12

        # Player labels
        pygame.draw.circle(self.screen, COL_PLAYER1, (28, y + 12), 10)
        self.screen.blit(self.font.render(f"You: {s1}", True, COL_TEXT), (44, y - 2))
        pygame.draw.circle(self.screen, COL_PLAYER2, (170, y + 12), 10)
        self.screen.blit(self.font.render(f"AI: {s2}", True, COL_TEXT), (186, y - 2))

        # Status
        if self.winner is not None:
            if self.winner == PLAYER1:
                txt, col = "You win!", (40, 160, 40)
            elif self.winner == PLAYER2:
                txt, col = "AI wins!", (200, 60, 60)
            else:
                txt, col = "Draw!", COL_TEXT
            lbl = self.font_big.render(txt, True, col)
            self.screen.blit(lbl, (BOARD_AREA_W // 2 - lbl.get_width() // 2, y - 4))
        elif self.anim_active:
            pass
        else:
            txt = "Your turn" if self.current_player == PLAYER1 else "AI thinking..."
            lbl = self.font.render(txt, True, COL_TEXT)
            self.screen.blit(lbl, (BOARD_AREA_W // 2 - lbl.get_width() // 2, y - 2))

        # Progress bar
        bar_y = y + 30
        bar_w = BOARD_AREA_W - 40
        bar_h = 10
        bar_x = 20
        pygame.draw.rect(self.screen, COL_PROGRESS_EMPTY, (bar_x, bar_y, bar_w, bar_h), border_radius=5)
        if total > 0:
            w1 = int(bar_w * s1 / total)
            w2 = int(bar_w * s2 / total)
            if w1 > 0:
                pygame.draw.rect(self.screen, COL_PROGRESS_P1, (bar_x, bar_y, w1, bar_h), border_radius=5)
            if w2 > 0:
                pygame.draw.rect(self.screen, COL_PROGRESS_P2, (bar_x + bar_w - w2, bar_y, w2, bar_h), border_radius=5)

        # Legend
        lx = BOARD_AREA_W - 230
        ly = y
        pygame.draw.rect(self.screen, COL_MOVE, (lx, ly, 12, 12), border_radius=2)
        self.screen.blit(self.font_sm.render("clone", True, COL_TEXT_DIM), (lx + 16, ly - 2))
        pygame.draw.rect(self.screen, COL_JUMP, (lx + 75, ly, 12, 12), border_radius=2)
        self.screen.blit(self.font_sm.render("jump", True, COL_TEXT_DIM), (lx + 91, ly - 2))

    def _draw_panel(self):
        px = BOARD_AREA_W
        # Panel background
        pygame.draw.rect(self.screen, COL_PANEL_BG, (px, 0, PANEL_W, WINDOW_H))
        pygame.draw.line(self.screen, (210, 205, 195), (px, 0), (px, WINDOW_H), 1)

        lx = px + 15

        # Difficulty
        self.screen.blit(self.font_sm.render("Difficulty:", True, COL_TEXT), (lx, 78))
        mx, my = pygame.mouse.get_pos()
        for rect, d in self.diff_btns:
            active = d == self.difficulty
            hover = rect.collidepoint(mx, my)
            col = COL_DIFF_ACTIVE if active else (COL_BTN_HOVER if hover else COL_DIFF_INACTIVE)
            tcol = COL_BTN_TEXT if active else COL_TEXT
            pygame.draw.rect(self.screen, col, rect, border_radius=6)
            lbl = self.font_sm.render(DIFFICULTY_NAMES[d], True, tcol)
            self.screen.blit(lbl, (rect.x + (rect.w - lbl.get_width()) // 2,
                                    rect.y + (rect.h - lbl.get_height()) // 2))

        # Win counter
        self.screen.blit(self.font_sm.render("Session score:", True, COL_TEXT), (lx, 145))
        wt = f"You {self.wins[PLAYER1]}  :  {self.wins[PLAYER2]} AI"
        draws = self.wins.get(0, 0)
        self.screen.blit(self.font.render(wt, True, COL_TEXT), (lx, 163))
        if draws:
            self.screen.blit(self.font_sm.render(f"Draws: {draws}", True, COL_TEXT_DIM), (lx, 190))

        # Move history
        self.screen.blit(self.font_sm.render("Move history:", True, COL_TEXT), (lx, 218))
        hr = self.hist_rect
        pygame.draw.rect(self.screen, COL_HIST_BG, hr, border_radius=4)
        clip = self.screen.get_clip()
        self.screen.set_clip(hr)

        item_h = 22
        visible = hr.h // item_h
        max_scroll = max(0, len(self.move_history) - visible)
        self.hist_scroll = min(self.hist_scroll, max_scroll)

        for i in range(len(self.move_history)):
            vi = i - self.hist_scroll
            if vi < 0:
                continue
            iy = hr.y + 4 + vi * item_h
            if iy > hr.y + hr.h - item_h:
                break
            player, mt, fr, to, caps = self.move_history[i]
            who = "You" if player == PLAYER1 else "AI"
            kind = "clone" if mt == "m" else "jump"
            cap_str = f" +{caps}" if caps > 0 else ""
            txt = f"{i + 1}. {who}: {kind} {fr + 1}-{to + 1}{cap_str}"
            col = COL_TEXT if player == PLAYER1 else COL_TEXT_DIM
            self.screen.blit(self.font_xs.render(txt, True, col), (hr.x + 6, iy))

        self.screen.set_clip(clip)

        # Scrollbar
        if len(self.move_history) > visible and visible > 0:
            sb_h = max(20, int(hr.h * visible / len(self.move_history)))
            sb_y = hr.y + int((hr.h - sb_h) * self.hist_scroll / max_scroll) if max_scroll > 0 else hr.y
            pygame.draw.rect(self.screen, COL_CELL_BORDER,
                             (hr.x + hr.w - 8, sb_y, 6, sb_h), border_radius=3)

        # Buttons
        self._draw_btn(self.btn_save, "Save")
        self._draw_btn(self.btn_load, "Load")
        can_undo = len(self.undo_stack) >= 2 and self.winner is None and not self.anim_active
        self._draw_btn(self.btn_undo, "Undo", enabled=can_undo)
        self._draw_btn(self.btn_new, "New Game")

    def _draw_btn(self, rect: pygame.Rect, text: str, enabled: bool = True):
        mx, my = pygame.mouse.get_pos()
        hover = rect.collidepoint(mx, my) and enabled
        if not enabled:
            col = COL_BTN_DISABLED
        elif hover:
            col = COL_BTN_HOVER
        else:
            col = COL_BTN
        pygame.draw.rect(self.screen, col, rect, border_radius=8)
        lbl = self.font_sm.render(text, True, COL_BTN_TEXT)
        self.screen.blit(lbl, (rect.x + (rect.w - lbl.get_width()) // 2,
                                rect.y + (rect.h - lbl.get_height()) // 2))

    # ------------------------------------------------------------------
    # Interaction
    # ------------------------------------------------------------------
    def cell_at(self, mx: float, my: float) -> int | None:
        for idx, (cx, cy) in enumerate(self.cell_pixels):
            if point_in_hex(mx, my, cx, cy):
                return idx
        return None

    def _update_highlights(self):
        self.highlighted.clear()
        if self.selected is None:
            return
        for mt, fr, to in self.legal:
            if fr == self.selected:
                self.highlighted[to] = mt

    def handle_click(self, mx: int, my: int):
        if self.anim_active:
            return

        # Panel buttons
        if self.btn_new.collidepoint(mx, my):
            self.new_game()
            return
        if self.btn_undo.collidepoint(mx, my):
            if len(self.undo_stack) >= 2 and self.winner is None:
                self.undo()
            return
        if self.btn_save.collidepoint(mx, my):
            self.save_game()
            return
        if self.btn_load.collidepoint(mx, my):
            self.load_game()
            return

        for rect, d in self.diff_btns:
            if rect.collidepoint(mx, my):
                self.difficulty = d
                return

        if self.winner is not None:
            return
        if self.current_player != PLAYER1:
            return

        idx = self.cell_at(mx, my)
        if idx is None:
            return

        if idx in self.highlighted:
            mt = self.highlighted[idx]
            self.snd_click.play()
            self._start_move_anim(mt, self.selected, idx)
            return

        if self.board.cells[idx].value == PLAYER1:
            self.snd_click.play()
            self.selected = idx
            self._update_highlights()
            return

        self.selected = None
        self._update_highlights()

    def _start_move_anim(self, mt: str, i_from: int, i_to: int):
        self.anim_active = True
        self.anim_phase = "move"
        self.anim_move_t = 0.0
        self.anim_from_px = self.cell_pixels[i_from]
        self.anim_to_px = self.cell_pixels[i_to]
        self.anim_player = self.current_player
        self.anim_move_data = (mt, i_from, i_to)
        self.selected = None
        self.highlighted.clear()

    def _finish_move_anim(self):
        mt, i_from, i_to = self.anim_move_data
        self._save_undo()
        captured = self.board.execute_move(i_from, i_to, mt)
        self.last_move = (i_from, i_to)
        self.move_history.append((self.current_player, mt, i_from, i_to, len(captured)))
        # Auto-scroll history
        item_h = 22
        visible = self.hist_rect.h // item_h
        if len(self.move_history) > visible:
            self.hist_scroll = len(self.move_history) - visible

        self.snd_place.play()

        if captured:
            self.snd_capture.play()
            self.anim_phase = "capture"
            self.anim_capture_cells = captured
            self.anim_capture_t = 0.0
        else:
            self._finish_turn()

    def _finish_capture_anim(self):
        self.anim_capture_cells = []
        self._finish_turn()

    def _finish_turn(self):
        self.anim_active = False
        self.anim_move_data = None
        next_player = self.board.opponent(self.current_player)
        w = self.board.find_winner(next_player)
        if w is not None:
            self.winner = w
            self.current_player = next_player
            self.wins[w] = self.wins.get(w, 0) + 1
            return

        self.current_player = next_player
        self.legal = self.board.legal_moves(self.current_player)

        if self.current_player == PLAYER2:
            self.ai_pending = True
            self.ai_timer = pygame.time.get_ticks()

    def ai_turn(self):
        move = choose_move(self.board, PLAYER2, self.difficulty)
        if move is None:
            self.winner = self.board.find_winner(PLAYER2)
            if self.winner is None:
                self.winner = PLAYER1
            self.wins[self.winner] = self.wins.get(self.winner, 0) + 1
            return
        mt, fr, to = move
        self._start_move_anim(mt, fr, to)

    def handle_scroll(self, dy: int, mx: int, my: int):
        if self.hist_rect.collidepoint(mx, my):
            self.hist_scroll = max(0, self.hist_scroll - dy)

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------
    def update(self, dt_ms: int):
        # Hover
        mx, my = pygame.mouse.get_pos()
        self.hover_cell = self.cell_at(mx, my) if mx < BOARD_AREA_W else None

        # Animations
        if self.anim_active:
            if self.anim_phase == "move":
                self.anim_move_t += dt_ms / ANIM_MOVE_MS
                if self.anim_move_t >= 1.0:
                    self.anim_move_t = 1.0
                    self._finish_move_anim()
            elif self.anim_phase == "capture":
                self.anim_capture_t += dt_ms / ANIM_CAPTURE_MS
                if self.anim_capture_t >= 1.0:
                    self._finish_capture_anim()

        # AI
        if self.ai_pending and self.winner is None and not self.anim_active:
            if pygame.time.get_ticks() - self.ai_timer >= AI_DELAY_MS:
                self.ai_pending = False
                self.ai_turn()

        # End-of-game sound
        if self.winner is not None and not self.end_sound_played:
            self.end_sound_played = True
            if self.winner == PLAYER1:
                self.snd_win.play()
            elif self.winner == PLAYER2:
                self.snd_lose.play()

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(*event.pos)
                elif event.type == pygame.MOUSEWHEEL:
                    mx, my = pygame.mouse.get_pos()
                    self.handle_scroll(event.y, mx, my)

            self.update(dt)
            self.draw()

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    App().run()
