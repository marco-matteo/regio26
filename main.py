"""
Population Simulation – pygame frontend.

Controls:
  Space        Play / Pause
  Right Arrow  Single step (when paused)
  Ctrl+O       Load world state (.json)
  Ctrl+S       Save world state (.json)
"""

import sys
import math
import pygame
import pygame.font
import tkinter as tk
from tkinter import filedialog

from world import World

# ---------------------------------------------------------------------------
# Colour palette
# ---------------------------------------------------------------------------
BG_DARK       = (15,  20,  30)
MAP_BG        = (22,  32,  48)
MAP_GRID      = (35,  50,  70)
MAP_BORDER    = (60,  90, 130)
PANEL_BG      = (18,  25,  38)
PANEL_BORDER  = (40,  60,  90)
TEXT_MAIN     = (210, 225, 240)
TEXT_DIM      = (100, 130, 160)
TEXT_ACCENT   = (80,  200, 255)
HIGHLIGHT     = (255, 200,  50)
BTN_NORMAL    = (35,  55,  85)
BTN_HOVER     = (50,  80, 120)
BTN_ACTIVE    = (25,  45,  70)
BTN_DISABLED  = (25,  35,  50)
BTN_TEXT      = (180, 210, 240)
RED_ACCENT    = (230,  80,  80)
GREEN_ACCENT  = ( 80, 200, 120)
INPUT_BG      = (28,  40,  58)
INPUT_ACTIVE  = (35,  55,  85)
INPUT_BORDER  = (50,  75, 110)
INPUT_FOCUS   = (80, 160, 220)

# ---------------------------------------------------------------------------
# Layout constants
# ---------------------------------------------------------------------------
WIN_W, WIN_H   = 1400, 800
MIN_W, MIN_H   = 1000, 600
RIGHT_PANEL_W  = 240   # citizen/location list
LEFT_PANEL_W   = 260   # citizen editor
MAP_MARGIN     = 10
STATUS_BAR_H   = 28
CTRL_BAR_H     = 48
ROW_H          = 28


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_emoji_font(size):
    for name in ["Segoe UI Emoji", "Apple Color Emoji",
                 "Noto Color Emoji", "Symbola", "DejaVu Sans"]:
        try:
            return pygame.font.SysFont(name, size)
        except Exception:
            pass
    return pygame.font.Font(None, size)


def world_to_screen(wx, wy, map_rect):
    sx = map_rect.x + int(wx / 10000 * map_rect.width)
    sy = map_rect.y + int(wy / 10000 * map_rect.height)
    return sx, sy


def draw_text(surface, text, font, color, x, y,
              anchor="topleft", max_width=None):
    if max_width:
        while font.size(text)[0] > max_width and len(text) > 3:
            text = text[:-2] + "\u2026"
    surf = font.render(text, True, color)
    rect = surf.get_rect(**{anchor: (x, y)})
    surface.blit(surf, rect)
    return rect


def draw_button(surface, rect, label, font,
                enabled=True, active=False, mouse_pos=None, color=None):
    hovered = rect.collidepoint(mouse_pos) if mouse_pos else False
    if not enabled:
        bg, tc = BTN_DISABLED, TEXT_DIM
    elif active:
        bg, tc = BTN_ACTIVE, TEXT_ACCENT
    elif hovered:
        bg, tc = BTN_HOVER, BTN_TEXT
    else:
        bg, tc = color or BTN_NORMAL, BTN_TEXT
    pygame.draw.rect(surface, bg, rect, border_radius=5)
    pygame.draw.rect(surface, MAP_BORDER, rect, 1, border_radius=5)
    draw_text(surface, label, font, tc, rect.centerx, rect.centery,
              anchor="center")
    return rect


# ---------------------------------------------------------------------------
# TextInput widget
# ---------------------------------------------------------------------------

class TextInput:
    def __init__(self, x=0, y=0, w=200, h=28, value="", max_len=80):
        self.rect    = pygame.Rect(x, y, w, h)
        self.value   = value
        self.max_len = max_len
        self.focused = False
        self.cursor  = len(value)

    def set_value(self, v):
        self.value  = str(v)
        self.cursor = len(self.value)

    def handle_event(self, event):
        """Return True if consumed."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            prev = self.focused
            self.focused = self.rect.collidepoint(event.pos)
            if self.focused:
                self.cursor = len(self.value)
            return self.focused

        if not self.focused:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                if self.cursor > 0:
                    self.value = self.value[:self.cursor-1] + self.value[self.cursor:]
                    self.cursor -= 1
            elif event.key == pygame.K_DELETE:
                self.value = self.value[:self.cursor] + self.value[self.cursor+1:]
            elif event.key == pygame.K_LEFT:
                self.cursor = max(0, self.cursor - 1)
            elif event.key == pygame.K_RIGHT:
                self.cursor = min(len(self.value), self.cursor + 1)
            elif event.key == pygame.K_HOME:
                self.cursor = 0
            elif event.key == pygame.K_END:
                self.cursor = len(self.value)
            elif event.key in (pygame.K_RETURN, pygame.K_TAB, pygame.K_ESCAPE):
                self.focused = False
            elif event.unicode and len(self.value) < self.max_len:
                self.value = (self.value[:self.cursor]
                              + event.unicode
                              + self.value[self.cursor:])
                self.cursor += 1
            return True
        return False

    def draw(self, surface, font):
        border_col = INPUT_FOCUS if self.focused else INPUT_BORDER
        pygame.draw.rect(surface, INPUT_ACTIVE if self.focused else INPUT_BG,
                         self.rect, border_radius=4)
        pygame.draw.rect(surface, border_col, self.rect, 1, border_radius=4)

        inner = self.rect.inflate(-8, 0)
        clip  = surface.get_clip()
        surface.set_clip(inner)

        text_surf = font.render(self.value, True, TEXT_MAIN)
        ty = self.rect.y + (self.rect.height - text_surf.get_height()) // 2
        cx_full = font.size(self.value[:self.cursor])[0]
        offset  = max(0, cx_full - inner.width + 4)
        surface.blit(text_surf, (inner.x - offset, ty))

        if self.focused and (pygame.time.get_ticks() // 500) % 2 == 0:
            cx = inner.x - offset + cx_full
            pygame.draw.line(surface, TEXT_ACCENT,
                             (cx, ty + 2), (cx, ty + text_surf.get_height() - 2))
        surface.set_clip(clip)


# ---------------------------------------------------------------------------
# Dropdown widget
# ---------------------------------------------------------------------------

class Dropdown:
    def __init__(self, x=0, y=0, w=200, h=28):
        self.rect     = pygame.Rect(x, y, w, h)
        self.options  = []
        self.selected = ""
        self.open     = False
        self._hover   = None

    def set_options(self, options, selected=""):
        self.options  = list(options)
        self.selected = selected if selected in self.options else (self.options[0] if self.options else "")
        self.open     = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.open = not self.open
                return True
            if self.open:
                for i, opt in enumerate(self.options):
                    r = pygame.Rect(self.rect.x,
                                    self.rect.bottom + i * ROW_H,
                                    self.rect.width, ROW_H)
                    if r.collidepoint(event.pos):
                        self.selected = opt
                        self.open     = False
                        return True
                self.open = False
            return False

        if event.type == pygame.MOUSEMOTION and self.open:
            self._hover = None
            for i in range(len(self.options)):
                r = pygame.Rect(self.rect.x,
                                self.rect.bottom + i * ROW_H,
                                self.rect.width, ROW_H)
                if r.collidepoint(event.pos):
                    self._hover = i
        return False

    def draw(self, surface, font):
        pygame.draw.rect(surface, INPUT_BG, self.rect, border_radius=4)
        pygame.draw.rect(surface, INPUT_FOCUS if self.open else INPUT_BORDER,
                         self.rect, 1, border_radius=4)
        draw_text(surface, self.selected, font, TEXT_MAIN,
                  self.rect.x + 8, self.rect.centery, "midleft",
                  self.rect.width - 24)
        draw_text(surface, "\u25b2" if self.open else "\u25bc", font, TEXT_DIM,
                  self.rect.right - 16, self.rect.centery, "midleft")

        if self.open:
            total_h = len(self.options) * ROW_H
            bg      = pygame.Rect(self.rect.x, self.rect.bottom,
                                  self.rect.width, total_h)
            pygame.draw.rect(surface, INPUT_BG, bg)
            pygame.draw.rect(surface, INPUT_FOCUS, bg, 1)
            for i, opt in enumerate(self.options):
                ry   = self.rect.bottom + i * ROW_H
                row  = pygame.Rect(self.rect.x, ry, self.rect.width, ROW_H)
                if opt == self.selected:
                    pygame.draw.rect(surface, BTN_ACTIVE, row)
                elif i == self._hover:
                    pygame.draw.rect(surface, BTN_HOVER, row)
                draw_text(surface, opt, font, TEXT_MAIN,
                          row.x + 8, row.centery, "midleft",
                          self.rect.width - 12)


# ---------------------------------------------------------------------------
# Citizen editor panel
# ---------------------------------------------------------------------------

class CitizenEditor:
    def __init__(self, font_sm, font_md):
        self.font_sm = font_sm
        self.font_md = font_md
        self.citizen_idx = None

        self.inp_icon      = TextInput(w=48,  h=28, max_len=4)
        self.inp_firstname = TextInput(w=200, h=28)
        self.inp_lastname  = TextInput(w=200, h=28)
        self.dd_home       = Dropdown(w=200, h=28)

        self._btn_save    = pygame.Rect(0, 0, 90, 28)
        self._btn_discard = pygame.Rect(0, 0, 90, 28)
        self._btn_close   = pygame.Rect(0, 0, 20, 20)

    def close(self):
        self.citizen_idx = None
        self.inp_icon.set_value("")
        self.inp_firstname.set_value("")
        self.inp_lastname.set_value("")
        self.dd_home.set_options([], "")
        self.dd_home._hover = None
        for w in (self.inp_icon, self.inp_firstname, self.inp_lastname):
            w.focused = False

    def load(self, citizen, idx, location_names):
        self.citizen_idx = idx
        self.inp_icon.set_value(citizen.icon)
        self.inp_firstname.set_value(citizen.first_name)
        self.inp_lastname.set_value(citizen.last_name)
        self.dd_home.set_options(location_names, citizen.home_location_name)
        for w in (self.inp_icon, self.inp_firstname, self.inp_lastname):
            w.focused = False

    def _layout(self, panel):
        px    = panel.x + 12
        fw    = panel.width - 24  # full field width
        icon_w = 48
        name_w = fw - icon_w - 8

        y = panel.y + 52
        self.inp_icon.rect      = pygame.Rect(px, y, icon_w, 28)
        self.inp_firstname.rect = pygame.Rect(px + icon_w + 8, y, name_w, 28)

        y += 50
        self.inp_lastname.rect  = pygame.Rect(px, y, fw, 28)

        y += 50
        self.dd_home.rect       = pygame.Rect(px, y, fw, 28)

        self._btn_close = pygame.Rect(panel.right - 34, panel.y + 8, 24, 24)

        bw = (fw - 8) // 2
        by = panel.bottom - 44
        self._btn_save    = pygame.Rect(px,          by, bw, 30)
        self._btn_discard = pygame.Rect(px + bw + 8, by, bw, 30)

    def handle_event(self, event, panel, world, mouse_pos):
        if self.citizen_idx is None:
            return False

        self._layout(panel)

        consumed = False
        for w in (self.inp_icon, self.inp_firstname, self.inp_lastname):
            if w.handle_event(event):
                consumed = True
        if self.dd_home.handle_event(event):
            consumed = True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self._btn_close.collidepoint(event.pos):
                self.close()
                return "close"
            if self._btn_save.collidepoint(event.pos):
                self._apply(world)
                return True
            if self._btn_discard.collidepoint(event.pos):
                c = world.citizens[self.citizen_idx]
                self.load(c, self.citizen_idx, list(world.locations.keys()))
                return True

        return consumed

    def _apply(self, world):
        if self.citizen_idx is None:
            return
        c = world.citizens[self.citizen_idx]
        c.icon               = self.inp_icon.value or c.icon
        c.first_name         = self.inp_firstname.value
        c.last_name          = self.inp_lastname.value
        c.home_location_name = self.dd_home.selected

    def draw(self, surface, panel, world, mouse_pos):
        pygame.draw.rect(surface, PANEL_BG, panel)
        pygame.draw.line(surface, PANEL_BORDER,
                         (panel.right - 1, panel.y),
                         (panel.right - 1, panel.bottom))

        if self.citizen_idx is None:
            draw_text(surface, "Select a citizen", self.font_sm, TEXT_DIM,
                      panel.centerx, panel.centery, "center")
            return

        self._layout(panel)
        c  = world.citizens[self.citizen_idx]
        px = panel.x + 12
        fw = panel.width - 24

        # header bar
        hdr = pygame.Rect(panel.x, panel.y, panel.width, 40)
        pygame.draw.rect(surface, BTN_ACTIVE, hdr)
        draw_text(surface, "Citizen Editor", self.font_md, TEXT_ACCENT,
                  px, panel.y + 12)
        draw_text(surface, "X", self.font_md, BTN_TEXT,
                  self._btn_close.centerx, self._btn_close.centery, "center")
        pygame.draw.rect(surface, MAP_BORDER, self._btn_close, 1, border_radius=5)
        draw_text(surface, "\u25cf unsaved", self.font_sm, HIGHLIGHT,
                  panel.right - 38, panel.y + 13, "topright")

        # icon + first name
        lbl_y = self.inp_icon.rect.y - 17
        draw_text(surface, "Icon", self.font_sm, TEXT_DIM, px, lbl_y)
        draw_text(surface, "First Name", self.font_sm, TEXT_DIM,
                  self.inp_firstname.rect.x, lbl_y)
        self.inp_icon.draw(surface, self.font_md)
        self.inp_firstname.draw(surface, self.font_md)

        # last name
        lbl_y2 = self.inp_lastname.rect.y - 17
        draw_text(surface, "Last Name", self.font_sm, TEXT_DIM, px, lbl_y2)
        self.inp_lastname.draw(surface, self.font_md)

        # home (label before dropdown so open list paints over it)
        lbl_y3 = self.dd_home.rect.y - 17
        draw_text(surface, "Home Location", self.font_sm, TEXT_DIM, px, lbl_y3)

        # status
        status_y = self.dd_home.rect.bottom + 18
        draw_text(surface, "Status", self.font_sm, TEXT_DIM, px, status_y)
        status = world.citizen_status(c)
        draw_text(surface, status, self.font_sm, GREEN_ACCENT,
                  px, status_y + 17, max_width=fw)

        # buttons
        draw_button(surface, self._btn_save,    "Save",    self.font_md,
                    mouse_pos=mouse_pos, color=(40, 100, 60))
        draw_button(surface, self._btn_discard, "Discard", self.font_md,
                    mouse_pos=mouse_pos, color=(100, 40, 40))

        # dropdown drawn last so its open list is on top of everything
        self.dd_home.draw(surface, self.font_sm)


# ---------------------------------------------------------------------------
# Main application
# ---------------------------------------------------------------------------

class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIN_W, WIN_H), pygame.RESIZABLE)
        pygame.display.set_caption("Population Simulation")

        self.font_sm       = pygame.font.SysFont("Consolas,Monaco,monospace", 13)
        self.font_md       = pygame.font.SysFont("Consolas,Monaco,monospace", 15)
        self.font_lg       = pygame.font.SysFont("Consolas,Monaco,monospace", 18)
        self.font_icon     = load_emoji_font(18)
        self.font_icon_map = load_emoji_font(16)

        self.clock   = pygame.time.Clock()
        self.world   = World()
        self.running = True

        self.sim_running = False
        self.sim_speed   = 20
        self._step_accum = 0.0

        self.selected_citizen_idx   = None
        self.selected_location_name = None
        self.citizen_scroll   = 0
        self.location_scroll  = 0
        self.tab = "citizens"

        self._dragging_speed = False

        self.editor = CitizenEditor(self.font_sm, self.font_md)

        self._tk_root = tk.Tk()
        self._tk_root.withdraw()

    # ------------------------------------------------------------------
    def run(self):
        while self.running:
            dt = self.clock.tick(60) / 1000.0
            self._handle_events()
            self._update(dt)
            self._draw()
        pygame.quit()
        sys.exit()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def _ctrl_rect(self):
        w, _ = self.screen.get_size()
        return pygame.Rect(0, 0, w, CTRL_BAR_H)

    def _status_rect(self):
        w, h = self.screen.get_size()
        return pygame.Rect(0, h - STATUS_BAR_H, w, STATUS_BAR_H)

    def _right_panel_rect(self):
        w, h = self.screen.get_size()
        return pygame.Rect(w - RIGHT_PANEL_W, CTRL_BAR_H,
                           RIGHT_PANEL_W, h - CTRL_BAR_H - STATUS_BAR_H)

    def _left_panel_rect(self):
        _, h = self.screen.get_size()
        return pygame.Rect(0, CTRL_BAR_H,
                           LEFT_PANEL_W, h - CTRL_BAR_H - STATUS_BAR_H)

    def _map_rect(self):
        w, h = self.screen.get_size()
        x0 = LEFT_PANEL_W + MAP_MARGIN
        x1 = w - RIGHT_PANEL_W - MAP_MARGIN
        avail_w = x1 - x0
        avail_h = h - CTRL_BAR_H - STATUS_BAR_H - MAP_MARGIN * 2
        side = min(avail_w, avail_h)
        x    = x0 + (avail_w - side) // 2
        y    = CTRL_BAR_H + MAP_MARGIN + (avail_h - side) // 2
        return pygame.Rect(x, y, side, side)

    def _ctrl_buttons(self):
        cr = self._ctrl_rect()
        x, y, bh = cr.x + 8, cr.y + 8, CTRL_BAR_H - 16
        return {
            "play":  pygame.Rect(x,       y, 80, bh),
            "step":  pygame.Rect(x + 88,  y, 80, bh),
            "open":  pygame.Rect(x + 176, y, 80, bh),
            "save":  pygame.Rect(x + 264, y, 80, bh),
            "speed": pygame.Rect(x + 370, y + bh // 2 - 4, 160, 8),
        }

    def _tab_buttons(self):
        p  = self._right_panel_rect()
        bw = p.width // 2
        return {
            "citizens":  pygame.Rect(p.x,      p.y, bw, 30),
            "locations": pygame.Rect(p.x + bw, p.y, bw, 30),
        }

    def _list_rect(self):
        p = self._right_panel_rect()
        return pygame.Rect(p.x, p.y + 30, p.width, p.height - 30)

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------

    def _handle_events(self):
        mp = pygame.mouse.get_pos()
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.KEYDOWN:
                # let focused text inputs eat keys first
                ate = False
                if self.editor.citizen_idx is not None:
                    for w in (self.editor.inp_icon,
                              self.editor.inp_firstname,
                              self.editor.inp_lastname):
                        if w.focused:
                            w.handle_event(event)
                            ate = True
                            break
                if ate:
                    continue
                mods = pygame.key.get_mods()
                if event.key == pygame.K_SPACE:
                    self._toggle_sim()
                elif event.key == pygame.K_RIGHT and not self.sim_running:
                    self.world.step()
                elif event.key == pygame.K_o and (mods & pygame.KMOD_CTRL):
                    self._open_file()
                elif event.key == pygame.K_s and (mods & pygame.KMOD_CTRL):
                    self._save_file()

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                lp = self._left_panel_rect()
                if lp.collidepoint(event.pos):
                    editor_result = self.editor.handle_event(event, lp, self.world, mp)
                    if editor_result == "close":
                        self.selected_citizen_idx = None
                        self.selected_location_name = None
                else:
                    self.editor.dd_home.open = False
                    self._handle_click(event.pos)

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._dragging_speed = False

            elif event.type == pygame.MOUSEMOTION:
                if self._dragging_speed:
                    self._drag_speed(event.pos[0])
                lp = self._left_panel_rect()
                if lp.collidepoint(event.pos):
                    self.editor.dd_home.handle_event(event)

            elif event.type == pygame.MOUSEWHEEL:
                rp = self._right_panel_rect()
                if rp.collidepoint(mp):
                    if self.tab == "citizens":
                        self.citizen_scroll  = max(0, self.citizen_scroll  - event.y)
                    else:
                        self.location_scroll = max(0, self.location_scroll - event.y)

    def _handle_click(self, pos):
        btns = self._ctrl_buttons()
        if btns["play"].collidepoint(pos):
            self._toggle_sim(); return
        if btns["step"].collidepoint(pos) and not self.sim_running:
            self.world.step(); return
        if btns["open"].collidepoint(pos):
            self._open_file(); return
        if btns["save"].collidepoint(pos):
            self._save_file(); return
        if btns["speed"].collidepoint(pos):
            self._dragging_speed = True
            self._drag_speed(pos[0]); return

        tabs = self._tab_buttons()
        if tabs["citizens"].collidepoint(pos):
            self.tab = "citizens"; return
        if tabs["locations"].collidepoint(pos):
            self.tab = "locations"; return

        lr = self._list_rect()
        if lr.collidepoint(pos):
            row_i = (pos[1] - lr.y) // ROW_H
            if self.tab == "citizens":
                idx = row_i + self.citizen_scroll
                if 0 <= idx < len(self.world.citizens):
                    self.selected_citizen_idx   = idx
                    self.selected_location_name = None
                    self.editor.load(self.world.citizens[idx], idx,
                                     list(self.world.locations.keys()))
            else:
                names = list(self.world.locations.keys())
                idx   = row_i + self.location_scroll
                if 0 <= idx < len(names):
                    self.selected_location_name = names[idx]
                    self.selected_citizen_idx   = None
            return

        mr = self._map_rect()
        if mr.collidepoint(pos):
            best_d, best_i = 20, None
            for i, c in enumerate(self.world.citizens):
                sx, sy = world_to_screen(c.x, c.y, mr)
                d = math.hypot(pos[0] - sx, pos[1] - sy)
                if d < best_d:
                    best_d, best_i = d, i
            if best_i is not None:
                self.selected_citizen_idx   = best_i
                self.selected_location_name = None
                self.editor.load(self.world.citizens[best_i], best_i,
                                 list(self.world.locations.keys()))

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def _update(self, dt):
        if self.sim_running and self.world.citizens:
            self._step_accum += dt * self.sim_speed
            steps = int(self._step_accum)
            self._step_accum -= steps
            for _ in range(steps):
                self.world.step()

    # ------------------------------------------------------------------
    # Draw
    # ------------------------------------------------------------------

    def _draw(self):
        mp = pygame.mouse.get_pos()
        self.screen.fill(BG_DARK)
        self._draw_ctrl_bar(mp)
        self._draw_map()
        self._draw_right_panel(mp)
        # editor last — its open dropdown floats over the map
        self.editor.draw(self.screen, self._left_panel_rect(), self.world, mp)
        self._draw_status_bar()
        pygame.display.flip()

    # --- ctrl bar ---

    def _draw_ctrl_bar(self, mp):
        cr = self._ctrl_rect()
        pygame.draw.rect(self.screen, PANEL_BG, cr)
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (0, CTRL_BAR_H - 1), (cr.width, CTRL_BAR_H - 1))
        btns = self._ctrl_buttons()
        draw_button(self.screen, btns["play"],
                    "Pause" if self.sim_running else "Play",
                    self.font_md, active=self.sim_running, mouse_pos=mp)
        draw_button(self.screen, btns["step"], "Step",
                    self.font_md, enabled=not self.sim_running, mouse_pos=mp)
        draw_button(self.screen, btns["open"], "Open",
                    self.font_md, mouse_pos=mp)
        draw_button(self.screen, btns["save"], "Save",
                    self.font_md, mouse_pos=mp)
        self._draw_speed_slider(btns["speed"], mp)
        draw_text(self.screen, self.world.time_str, self.font_lg, TEXT_ACCENT,
                  cr.right - 12, cr.centery, "midright")

    def _draw_speed_slider(self, track, mp):
        draw_text(self.screen, f"Speed: {self.sim_speed}\u00d7", self.font_sm,
                  TEXT_DIM, track.x + 250, track.centery, "midright")
        pygame.draw.rect(self.screen, BTN_NORMAL, track, border_radius=4)
        ratio   = (self.sim_speed - 1) / 299
        thumb_x = track.x + int(ratio * track.width)
        thumb   = pygame.Rect(thumb_x - 6, track.y - 4, 12, 16)
        col = TEXT_ACCENT if track.collidepoint(mp) else BTN_HOVER
        pygame.draw.rect(self.screen, col, thumb, border_radius=3)

    def _drag_speed(self, mx):
        track = self._ctrl_buttons()["speed"]
        ratio  = max(0.0, min(1.0, (mx - track.x) / track.width))
        self.sim_speed = max(1, int(1 + ratio * 299))

    # --- map ---

    def _draw_map(self):
        mr = self._map_rect()
        pygame.draw.rect(self.screen, MAP_BG, mr)
        pygame.draw.rect(self.screen, MAP_BORDER, mr, 2)
        for i in range(1, 10):
            f  = i / 10
            gx = mr.x + int(f * mr.width)
            gy = mr.y + int(f * mr.height)
            pygame.draw.line(self.screen, MAP_GRID, (gx, mr.y), (gx, mr.bottom))
            pygame.draw.line(self.screen, MAP_GRID, (mr.x, gy), (mr.right, gy))

        for name, loc in self.world.locations.items():
            sx, sy = world_to_screen(loc.x, loc.y, mr)
            is_sel = (name == self.selected_location_name)
            if is_sel:
                pygame.draw.circle(self.screen, HIGHLIGHT, (sx, sy), 10, 2)
            s = self.font_icon_map.render(loc.icon, True,
                                          HIGHLIGHT if is_sel else TEXT_DIM)
            self.screen.blit(s, s.get_rect(center=(sx, sy)))

        if self.selected_citizen_idx is not None:
            idx = self.selected_citizen_idx
            if 0 <= idx < len(self.world.citizens):
                c = self.world.citizens[idx]
                if c.schedule:
                    tod    = self.world.time_of_day_minutes
                    ev_idx = self.world._current_event_index(c, tod)
                    target = self.world.locations.get(
                        c.schedule[ev_idx].target_location_name)
                    if target:
                        sx, sy = world_to_screen(c.x, c.y, mr)
                        tx, ty = world_to_screen(target.x, target.y, mr)
                        pygame.draw.line(self.screen, (80, 200, 255),
                                         (sx, sy), (tx, ty), 1)

        for i, c in enumerate(self.world.citizens):
            sx, sy = world_to_screen(c.x, c.y, mr)
            is_sel = (i == self.selected_citizen_idx)
            if is_sel:
                pygame.draw.circle(self.screen, HIGHLIGHT, (sx, sy), 12, 2)
            s = self.font_icon_map.render(c.icon, True,
                                          HIGHLIGHT if is_sel else TEXT_MAIN)
            self.screen.blit(s, s.get_rect(center=(sx, sy)))

    # --- right panel ---

    def _draw_right_panel(self, mp):
        p = self._right_panel_rect()
        pygame.draw.rect(self.screen, PANEL_BG, p)
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (p.x, p.y), (p.x, p.bottom))

        tabs = self._tab_buttons()
        for key, lbl in [("citizens", "Citizens"), ("locations", "Locations")]:
            r = tabs[key]
            is_a = (self.tab == key)
            pygame.draw.rect(self.screen, BTN_ACTIVE if is_a else BTN_NORMAL, r)
            draw_text(self.screen, lbl, self.font_md,
                      TEXT_ACCENT if is_a else TEXT_DIM,
                      r.centerx, r.centery, "center")
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (p.x, p.y + 30), (p.right, p.y + 30))

        lr = self._list_rect()
        if self.tab == "citizens":
            self._draw_citizen_list(lr)
        else:
            self._draw_location_list(lr)

    def _draw_citizen_list(self, lr):
        clip    = self.screen.get_clip()
        self.screen.set_clip(lr)
        visible = lr.height // ROW_H
        total   = len(self.world.citizens)
        self.citizen_scroll = max(0, min(self.citizen_scroll,
                                         max(0, total - visible)))
        for i in range(visible + 1):
            idx = i + self.citizen_scroll
            if idx >= total:
                break
            c   = self.world.citizens[idx]
            ry  = lr.y + i * ROW_H
            row = pygame.Rect(lr.x, ry, lr.width, ROW_H)
            if idx == self.selected_citizen_idx:
                pygame.draw.rect(self.screen, BTN_ACTIVE, row)
            elif row.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(self.screen, BTN_HOVER, row)
            s = self.font_icon.render(c.icon, True, TEXT_MAIN)
            self.screen.blit(s, (lr.x + 6, ry + 5))
            draw_text(self.screen, f"{c.first_name} {c.last_name}",
                      self.font_sm, TEXT_MAIN,
                      lr.x + 30, ry + 8, max_width=lr.width - 34)
        self.screen.set_clip(clip)
        if total > visible:
            bh = int(lr.height * visible / total)
            by = lr.y + int(lr.height * self.citizen_scroll / total)
            pygame.draw.rect(self.screen, PANEL_BORDER,
                             pygame.Rect(lr.right - 4, by, 3, bh), border_radius=2)

    def _draw_location_list(self, lr):
        clip    = self.screen.get_clip()
        self.screen.set_clip(lr)
        names   = list(self.world.locations.keys())
        visible = lr.height // ROW_H
        total   = len(names)
        self.location_scroll = max(0, min(self.location_scroll,
                                           max(0, total - visible)))
        for i in range(visible + 1):
            idx = i + self.location_scroll
            if idx >= total:
                break
            name = names[idx]
            loc  = self.world.locations[name]
            ry   = lr.y + i * ROW_H
            row  = pygame.Rect(lr.x, ry, lr.width, ROW_H)
            if name == self.selected_location_name:
                pygame.draw.rect(self.screen, BTN_ACTIVE, row)
            elif row.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(self.screen, BTN_HOVER, row)
            s = self.font_icon.render(loc.icon, True, TEXT_MAIN)
            self.screen.blit(s, (lr.x + 6, ry + 5))
            draw_text(self.screen, name, self.font_sm, TEXT_MAIN,
                      lr.x + 30, ry + 8, max_width=lr.width - 34)
        self.screen.set_clip(clip)
        if total > visible:
            bh = int(lr.height * visible / total)
            by = lr.y + int(lr.height * self.location_scroll / total)
            pygame.draw.rect(self.screen, PANEL_BORDER,
                             pygame.Rect(lr.right - 4, by, 3, bh), border_radius=2)

    # --- status bar ---

    def _draw_status_bar(self):
        sr = self._status_rect()
        pygame.draw.rect(self.screen, PANEL_BG, sr)
        pygame.draw.line(self.screen, PANEL_BORDER, (0, sr.y), (sr.right, sr.y))
        info = (f"Citizens: {len(self.world.citizens)}   "
                f"Locations: {len(self.world.locations)}   "
                f"{'● RUNNING' if self.sim_running else '  PAUSED'}   "
                f"Step: {self.world.elapsed_minutes}")
        draw_text(self.screen, info, self.font_sm, TEXT_DIM, 8, sr.y + 7)
        hint = "Space: play/pause   \u2192: step   Ctrl+O: open   Ctrl+S: save"
        draw_text(self.screen, hint, self.font_sm, TEXT_DIM,
                  sr.right - 8, sr.y + 7, "topright")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _toggle_sim(self):
        if not self.world.citizens and not self.sim_running:
            return
        self.sim_running = not self.sim_running
        self._step_accum = 0.0

    def _open_file(self):
        self.sim_running = False
        path = filedialog.askopenfilename(
            title="Open World State",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            parent=self._tk_root)
        if path:
            try:
                self.world.load(path)
                self.selected_citizen_idx   = None
                self.selected_location_name = None
                self.citizen_scroll  = 0
                self.location_scroll = 0
                self.editor.close()
            except Exception as e:
                print(f"Error loading: {e}")

    def _save_file(self):
        self.sim_running = False
        path = filedialog.asksaveasfilename(
            title="Save World State",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            parent=self._tk_root)
        if path:
            try:
                self.world.save(path)
            except Exception as e:
                print(f"Error saving: {e}")


if __name__ == "__main__":
    App().run()
