"""
Population Simulation – pygame frontend.

Controls:
  Space        Play / Pause
  Right Arrow  Single step (when paused)
  Ctrl+O       Load world state (.json)
  Ctrl+S       Save world state (.json)
  Scroll       Speed slider (UI) or mouse-wheel on map to zoom (future)
"""

import sys
import os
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

# ---------------------------------------------------------------------------
# Layout constants
# ---------------------------------------------------------------------------
WIN_W, WIN_H     = 1280, 800
MIN_W,  MIN_H    = 900,  600
PANEL_W          = 260
MAP_MARGIN       = 12
STATUS_BAR_H     = 28
CTRL_BAR_H       = 48

# ---------------------------------------------------------------------------
# Utility helpers
# ---------------------------------------------------------------------------

def load_emoji_font(size: int) -> pygame.font.Font:
    """Try to load a font with good emoji support, fall back to default."""
    candidates = [
        "Segoe UI Emoji", "Apple Color Emoji", "Noto Color Emoji",
        "Symbola", "DejaVu Sans",
    ]
    for name in candidates:
        try:
            f = pygame.font.SysFont(name, size)
            return f
        except Exception:
            pass
    return pygame.font.Font(None, size)


def world_to_screen(wx: float, wy: float,
                    map_rect: pygame.Rect) -> tuple[int, int]:
    """Map world coordinates (0-10000) → screen pixel inside map_rect."""
    sx = map_rect.x + int(wx / 10000 * map_rect.width)
    sy = map_rect.y + int(wy / 10000 * map_rect.height)
    return sx, sy


def draw_text(surface, text, font, color, x, y,
              anchor="topleft", max_width=None):
    if max_width:
        # crude truncation
        while font.size(text)[0] > max_width and len(text) > 4:
            text = text[:-2] + "…"
    surf = font.render(text, True, color)
    rect = surf.get_rect(**{anchor: (x, y)})
    surface.blit(surf, rect)
    return rect


def button(surface, rect: pygame.Rect, label: str, font,
           enabled=True, active=False, mouse_pos=None) -> pygame.Rect:
    """Draw a button and return its rect."""
    hovered = rect.collidepoint(mouse_pos) if mouse_pos else False
    if not enabled:
        col = BTN_DISABLED
        tcol = TEXT_DIM
    elif active:
        col = BTN_ACTIVE
        tcol = TEXT_ACCENT
    elif hovered:
        col = BTN_HOVER
        tcol = BTN_TEXT
    else:
        col = BTN_NORMAL
        tcol = BTN_TEXT

    pygame.draw.rect(surface, col, rect, border_radius=5)
    pygame.draw.rect(surface, MAP_BORDER, rect, 1, border_radius=5)
    draw_text(surface, label, font, tcol, rect.centerx, rect.centery,
              anchor="center")
    return rect


# ---------------------------------------------------------------------------
# Main application
# ---------------------------------------------------------------------------

class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode(
            (WIN_W, WIN_H), pygame.RESIZABLE)
        pygame.display.set_caption("Population Simulation")

        # fonts
        self.font_sm  = pygame.font.SysFont("Consolas,Monaco,monospace", 13)
        self.font_md  = pygame.font.SysFont("Consolas,Monaco,monospace", 15)
        self.font_lg  = pygame.font.SysFont("Consolas,Monaco,monospace", 18)
        self.font_xl  = pygame.font.SysFont("Consolas,Monaco,monospace", 22)
        self.font_icon = load_emoji_font(18)
        self.font_icon_map = load_emoji_font(16)

        self.clock  = pygame.time.Clock()
        self.world  = World()
        self.running = True

        # simulation state
        self.sim_running  = False
        self.sim_speed    = 20     # steps per second
        self._step_accum  = 0.0   # fractional steps accumulated

        # UI state
        self.selected_citizen_idx: int | None = None
        self.selected_location_name: str | None = None
        self.citizen_scroll = 0
        self.location_scroll = 0
        self.tab = "citizens"   # "citizens" | "locations"

        # double-buffer surface for map
        self._map_surf: pygame.Surface | None = None

        # speed slider drag
        self._dragging_speed = False

        # status message
        self._status_msg = "No world loaded. Press Ctrl+O to open a world state."

        # Tk root for file dialogs (hidden)
        self._tk_root = tk.Tk()
        self._tk_root.withdraw()

    # ------------------------------------------------------------------

    def run(self):
        while self.running:
            dt = self.clock.tick(60) / 1000.0   # seconds
            self._handle_events()
            self._update(dt)
            self._draw()
        pygame.quit()
        sys.exit()

    # ------------------------------------------------------------------
    # Event handling
    # ------------------------------------------------------------------

    def _handle_events(self):
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            elif event.type == pygame.VIDEORESIZE:
                pass  # handled automatically with RESIZABLE

            elif event.type == pygame.KEYDOWN:
                mods = pygame.key.get_mods()
                if event.key == pygame.K_SPACE:
                    self._toggle_sim()
                elif event.key == pygame.K_RIGHT and not self.sim_running:
                    self.world.step()
                elif event.key == pygame.K_o and (mods & pygame.KMOD_CTRL):
                    self._open_file()
                elif event.key == pygame.K_s and (mods & pygame.KMOD_CTRL):
                    self._save_file()

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    self._handle_click(event.pos)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    self._dragging_speed = False

            elif event.type == pygame.MOUSEMOTION:
                if self._dragging_speed:
                    self._update_speed_from_mouse(event.pos[0])

            elif event.type == pygame.MOUSEWHEEL:
                # scroll citizen / location list
                panel_rect = self._get_panel_rect()
                if panel_rect.collidepoint(mouse_pos):
                    if self.tab == "citizens":
                        self.citizen_scroll = max(
                            0, self.citizen_scroll - event.y)
                    else:
                        self.location_scroll = max(
                            0, self.location_scroll - event.y)

    def _handle_click(self, pos):
        w, h = self.screen.get_size()

        # --- control bar buttons ---
        ctrl_rect = self._get_ctrl_rect()
        btns = self._get_ctrl_buttons(ctrl_rect)

        if btns["play"].collidepoint(pos):
            self._toggle_sim()
            return
        if btns["step"].collidepoint(pos) and not self.sim_running:
            self.world.step()
            return
        if btns["open"].collidepoint(pos):
            self._open_file()
            return
        if btns["save"].collidepoint(pos):
            self._save_file()
            return
        if btns["speed_track"].collidepoint(pos):
            self._dragging_speed = True
            self._update_speed_from_mouse(pos[0])
            return

        # --- tab buttons ---
        tab_btns = self._get_tab_buttons()
        if tab_btns["citizens"].collidepoint(pos):
            self.tab = "citizens"
            return
        if tab_btns["locations"].collidepoint(pos):
            self.tab = "locations"
            return

        # --- citizen list ---
        if self.tab == "citizens":
            list_rect = self._get_list_rect()
            if list_rect.collidepoint(pos):
                row_h = 28
                idx = (pos[1] - list_rect.y) // row_h + self.citizen_scroll
                if 0 <= idx < len(self.world.citizens):
                    self.selected_citizen_idx = idx
                    self.selected_location_name = None
                return

        # --- location list ---
        if self.tab == "locations":
            list_rect = self._get_list_rect()
            if list_rect.collidepoint(pos):
                row_h = 28
                names = list(self.world.locations.keys())
                idx = (pos[1] - list_rect.y) // row_h + self.location_scroll
                if 0 <= idx < len(names):
                    self.selected_location_name = names[idx]
                    self.selected_citizen_idx = None
                return

        # --- map click: select closest citizen ---
        map_rect = self._get_map_rect()
        if map_rect.collidepoint(pos):
            best_dist = 20   # pixels
            best_idx  = None
            for i, c in enumerate(self.world.citizens):
                sx, sy = world_to_screen(c.x, c.y, map_rect)
                d = math.hypot(pos[0] - sx, pos[1] - sy)
                if d < best_dist:
                    best_dist = d
                    best_idx = i
            if best_idx is not None:
                self.selected_citizen_idx = best_idx
                self.selected_location_name = None

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def _update(self, dt: float):
        if self.sim_running and self.world.citizens:
            self._step_accum += dt * self.sim_speed
            steps = int(self._step_accum)
            self._step_accum -= steps
            for _ in range(steps):
                self.world.step()

    # ------------------------------------------------------------------
    # Layout helpers
    # ------------------------------------------------------------------

    def _get_ctrl_rect(self) -> pygame.Rect:
        w, h = self.screen.get_size()
        return pygame.Rect(0, 0, w, CTRL_BAR_H)

    def _get_status_rect(self) -> pygame.Rect:
        w, h = self.screen.get_size()
        return pygame.Rect(0, h - STATUS_BAR_H, w, STATUS_BAR_H)

    def _get_panel_rect(self) -> pygame.Rect:
        w, h = self.screen.get_size()
        return pygame.Rect(w - PANEL_W, CTRL_BAR_H,
                           PANEL_W, h - CTRL_BAR_H - STATUS_BAR_H)

    def _get_map_rect(self) -> pygame.Rect:
        w, h = self.screen.get_size()
        avail_w = w - PANEL_W - MAP_MARGIN * 2
        avail_h = h - CTRL_BAR_H - STATUS_BAR_H - MAP_MARGIN * 2
        side = min(avail_w, avail_h)
        x = MAP_MARGIN
        y = CTRL_BAR_H + MAP_MARGIN + (avail_h - side) // 2
        return pygame.Rect(x, y, side, side)

    def _get_ctrl_buttons(self, ctrl_rect: pygame.Rect) -> dict[str, pygame.Rect]:
        x, y = ctrl_rect.x + 8, ctrl_rect.y + 8
        bh = CTRL_BAR_H - 16
        play_r  = pygame.Rect(x,       y, 80, bh)
        step_r  = pygame.Rect(x + 88,  y, 80, bh)
        open_r  = pygame.Rect(x + 176, y, 80, bh)
        save_r  = pygame.Rect(x + 264, y, 80, bh)
        # speed slider
        spd_x = x + 370
        spd_w = 160
        spd_track = pygame.Rect(spd_x, y + bh // 2 - 4, spd_w, 8)
        return {
            "play": play_r, "step": step_r,
            "open": open_r, "save": save_r,
            "speed_track": spd_track,
        }

    def _get_tab_buttons(self) -> dict[str, pygame.Rect]:
        panel = self._get_panel_rect()
        bw = panel.width // 2
        bh = 30
        return {
            "citizens":  pygame.Rect(panel.x,      panel.y, bw, bh),
            "locations": pygame.Rect(panel.x + bw, panel.y, bw, bh),
        }

    def _get_list_rect(self) -> pygame.Rect:
        panel = self._get_panel_rect()
        tabs_h = 30
        detail_h = 120 if (self.tab == "citizens" and
                           self.selected_citizen_idx is not None) else 0
        y = panel.y + tabs_h
        h = panel.height - tabs_h - detail_h
        return pygame.Rect(panel.x, y, panel.width, h)

    # ------------------------------------------------------------------
    # Drawing
    # ------------------------------------------------------------------

    def _draw(self):
        w, h = self.screen.get_size()
        mouse_pos = pygame.mouse.get_pos()
        self.screen.fill(BG_DARK)

        self._draw_ctrl_bar(mouse_pos)
        self._draw_map()
        self._draw_panel(mouse_pos)
        self._draw_status_bar()

        pygame.display.flip()

    # --- control bar ---------------------------------------------------------

    def _draw_ctrl_bar(self, mouse_pos):
        ctrl_rect = self._get_ctrl_rect()
        pygame.draw.rect(self.screen, PANEL_BG, ctrl_rect)
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (0, CTRL_BAR_H - 1), (ctrl_rect.width, CTRL_BAR_H - 1))

        btns = self._get_ctrl_buttons(ctrl_rect)

        # play/pause
        play_label = "⏸ Pause" if self.sim_running else "▶  Play"
        button(self.screen, btns["play"], play_label, self.font_md,
               active=self.sim_running, mouse_pos=mouse_pos)

        # step
        button(self.screen, btns["step"], "⏭ Step", self.font_md,
               enabled=not self.sim_running, mouse_pos=mouse_pos)

        # open / save
        button(self.screen, btns["open"], "📂 Open", self.font_md,
               mouse_pos=mouse_pos)
        button(self.screen, btns["save"], "💾 Save", self.font_md,
               mouse_pos=mouse_pos)

        # speed slider
        self._draw_speed_slider(btns["speed_track"], mouse_pos)

        # clock
        time_str = self.world.time_str
        draw_text(self.screen, time_str, self.font_lg, TEXT_ACCENT,
                  ctrl_rect.right - 12, ctrl_rect.centery, anchor="midright")

    def _draw_speed_slider(self, track_rect: pygame.Rect, mouse_pos):
        # draw label
        lx = track_rect.x - 4
        draw_text(self.screen, f"Speed: {self.sim_speed}×", self.font_sm,
                  TEXT_DIM, lx, track_rect.centery, anchor="midright")

        # track
        pygame.draw.rect(self.screen, BTN_NORMAL, track_rect, border_radius=4)

        # thumb
        max_speed = 300
        ratio = (self.sim_speed - 1) / (max_speed - 1)
        thumb_x = track_rect.x + int(ratio * track_rect.width)
        thumb_rect = pygame.Rect(thumb_x - 6, track_rect.y - 4, 12, 16)
        col = TEXT_ACCENT if track_rect.collidepoint(mouse_pos) else BTN_HOVER
        pygame.draw.rect(self.screen, col, thumb_rect, border_radius=3)

    def _update_speed_from_mouse(self, mx: int):
        ctrl_rect = self._get_ctrl_rect()
        btns = self._get_ctrl_buttons(ctrl_rect)
        track = btns["speed_track"]
        ratio = max(0.0, min(1.0, (mx - track.x) / track.width))
        self.sim_speed = max(1, int(1 + ratio * 299))

    # --- map -----------------------------------------------------------------

    def _draw_map(self):
        map_rect = self._get_map_rect()

        # background + border
        pygame.draw.rect(self.screen, MAP_BG, map_rect)
        pygame.draw.rect(self.screen, MAP_BORDER, map_rect, 2)

        # grid lines every 1000m
        for i in range(1, 10):
            frac = i / 10
            gx = map_rect.x + int(frac * map_rect.width)
            gy = map_rect.y + int(frac * map_rect.height)
            pygame.draw.line(self.screen, MAP_GRID,
                             (gx, map_rect.y), (gx, map_rect.bottom), 1)
            pygame.draw.line(self.screen, MAP_GRID,
                             (map_rect.x, gy), (map_rect.right, gy), 1)

        # locations
        for name, loc in self.world.locations.items():
            sx, sy = world_to_screen(loc.x, loc.y, map_rect)
            is_sel = (name == self.selected_location_name)
            col = HIGHLIGHT if is_sel else TEXT_DIM
            if is_sel:
                pygame.draw.circle(self.screen, HIGHLIGHT, (sx, sy), 10, 2)
            icon_surf = self.font_icon_map.render(loc.icon, True, col)
            self.screen.blit(icon_surf,
                             icon_surf.get_rect(center=(sx, sy)))

        # selected citizen path line
        if self.selected_citizen_idx is not None:
            idx = self.selected_citizen_idx
            if 0 <= idx < len(self.world.citizens):
                c = self.world.citizens[idx]
                if c.schedule:
                    tod = self.world.time_of_day_minutes
                    ev_idx = self.world._current_event_index(c, tod)
                    ev = c.schedule[ev_idx]
                    target = self.world.locations.get(ev.target_location_name)
                    if target:
                        sx, sy = world_to_screen(c.x, c.y, map_rect)
                        tx, ty = world_to_screen(target.x, target.y, map_rect)
                        pygame.draw.line(self.screen, (*TEXT_ACCENT, 80),
                                         (sx, sy), (tx, ty), 1)

        # citizens
        for i, c in enumerate(self.world.citizens):
            sx, sy = world_to_screen(c.x, c.y, map_rect)
            is_sel = (i == self.selected_citizen_idx)
            if is_sel:
                pygame.draw.circle(self.screen, HIGHLIGHT, (sx, sy), 12, 2)
            icon_surf = self.font_icon_map.render(c.icon, True,
                                                   HIGHLIGHT if is_sel else TEXT_MAIN)
            self.screen.blit(icon_surf,
                             icon_surf.get_rect(center=(sx, sy)))

    # --- panel ---------------------------------------------------------------

    def _draw_panel(self, mouse_pos):
        panel = self._get_panel_rect()
        pygame.draw.rect(self.screen, PANEL_BG, panel)
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (panel.x, panel.y), (panel.x, panel.bottom))

        # tab buttons
        tab_btns = self._get_tab_buttons()
        for key, lbl in [("citizens", "Citizens"), ("locations", "Locations")]:
            is_active = (self.tab == key)
            r = tab_btns[key]
            pygame.draw.rect(self.screen,
                             BTN_ACTIVE if is_active else BTN_NORMAL, r)
            draw_text(self.screen, lbl, self.font_md,
                      TEXT_ACCENT if is_active else TEXT_DIM,
                      r.centerx, r.centery, anchor="center")
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (panel.x, panel.y + 30), (panel.right, panel.y + 30))

        list_rect = self._get_list_rect()

        if self.tab == "citizens":
            self._draw_citizen_list(list_rect)
            self._draw_citizen_detail(panel, list_rect)
        else:
            self._draw_location_list(list_rect)
            self._draw_location_detail(panel, list_rect)

    def _draw_citizen_list(self, list_rect: pygame.Rect):
        row_h = 28
        # clip
        clip = self.screen.get_clip()
        self.screen.set_clip(list_rect)

        visible = list_rect.height // row_h
        total = len(self.world.citizens)
        self.citizen_scroll = max(0, min(self.citizen_scroll,
                                         max(0, total - visible)))

        for i in range(visible + 1):
            idx = i + self.citizen_scroll
            if idx >= total:
                break
            c = self.world.citizens[idx]
            ry = list_rect.y + i * row_h
            row_r = pygame.Rect(list_rect.x, ry, list_rect.width, row_h)
            if idx == self.selected_citizen_idx:
                pygame.draw.rect(self.screen, BTN_ACTIVE, row_r)
            elif row_r.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(self.screen, BTN_HOVER, row_r)

            # icon
            icon_s = self.font_icon.render(c.icon, True, TEXT_MAIN)
            self.screen.blit(icon_s, (list_rect.x + 6, ry + 5))
            # name
            name = f"{c.first_name} {c.last_name}"
            draw_text(self.screen, name, self.font_sm, TEXT_MAIN,
                      list_rect.x + 30, ry + 8, max_width=list_rect.width - 34)

        self.screen.set_clip(clip)

        # scroll indicator
        if total > visible:
            bar_h = int(list_rect.height * visible / total)
            bar_y = list_rect.y + int(
                list_rect.height * self.citizen_scroll / total)
            pygame.draw.rect(self.screen, PANEL_BORDER,
                             pygame.Rect(list_rect.right - 4, bar_y, 3, bar_h),
                             border_radius=2)

    def _draw_citizen_detail(self, panel: pygame.Rect, list_rect: pygame.Rect):
        if self.selected_citizen_idx is None:
            return
        idx = self.selected_citizen_idx
        if idx >= len(self.world.citizens):
            return
        c = self.world.citizens[idx]
        detail_y = list_rect.bottom
        detail_h = panel.bottom - detail_y
        if detail_h < 10:
            return

        pygame.draw.line(self.screen, PANEL_BORDER,
                         (panel.x, detail_y), (panel.right, detail_y))

        y = detail_y + 6
        draw_text(self.screen, f"{c.icon}  {c.first_name} {c.last_name}",
                  self.font_md, TEXT_ACCENT, panel.x + 8, y,
                  max_width=panel.width - 12)
        y += 20
        draw_text(self.screen, f"Home: {c.home_location_name}",
                  self.font_sm, TEXT_DIM, panel.x + 8, y,
                  max_width=panel.width - 12)
        y += 18
        status = self.world.citizen_status(c)
        draw_text(self.screen, f"Status: {status}",
                  self.font_sm, GREEN_ACCENT, panel.x + 8, y,
                  max_width=panel.width - 12)
        y += 18
        # mini schedule summary
        draw_text(self.screen, "Schedule:", self.font_sm, TEXT_DIM,
                  panel.x + 8, y)
        y += 16
        for ev in c.schedule[:4]:
            draw_text(self.screen,
                      f"  {ev.time_str}  {ev.activity[:12]}",
                      self.font_sm, TEXT_DIM, panel.x + 8, y,
                      max_width=panel.width - 12)
            y += 15
            if y > panel.bottom - 4:
                break

    def _draw_location_list(self, list_rect: pygame.Rect):
        row_h = 28
        clip = self.screen.get_clip()
        self.screen.set_clip(list_rect)

        names = list(self.world.locations.keys())
        visible = list_rect.height // row_h
        total = len(names)
        self.location_scroll = max(0, min(self.location_scroll,
                                           max(0, total - visible)))

        for i in range(visible + 1):
            idx = i + self.location_scroll
            if idx >= total:
                break
            name = names[idx]
            loc = self.world.locations[name]
            ry = list_rect.y + i * row_h
            row_r = pygame.Rect(list_rect.x, ry, list_rect.width, row_h)
            if name == self.selected_location_name:
                pygame.draw.rect(self.screen, BTN_ACTIVE, row_r)
            elif row_r.collidepoint(pygame.mouse.get_pos()):
                pygame.draw.rect(self.screen, BTN_HOVER, row_r)

            icon_s = self.font_icon.render(loc.icon, True, TEXT_MAIN)
            self.screen.blit(icon_s, (list_rect.x + 6, ry + 5))
            draw_text(self.screen, name, self.font_sm, TEXT_MAIN,
                      list_rect.x + 30, ry + 8,
                      max_width=list_rect.width - 34)

        self.screen.set_clip(clip)

        if total > visible:
            bar_h = int(list_rect.height * visible / total)
            bar_y = list_rect.y + int(
                list_rect.height * self.location_scroll / total)
            pygame.draw.rect(self.screen, PANEL_BORDER,
                             pygame.Rect(list_rect.right - 4, bar_y, 3, bar_h),
                             border_radius=2)

    def _draw_location_detail(self, panel: pygame.Rect, list_rect: pygame.Rect):
        if self.selected_location_name is None:
            return
        loc = self.world.locations.get(self.selected_location_name)
        if loc is None:
            return
        detail_y = list_rect.bottom
        detail_h = panel.bottom - detail_y
        if detail_h < 10:
            return

        pygame.draw.line(self.screen, PANEL_BORDER,
                         (panel.x, detail_y), (panel.right, detail_y))

        y = detail_y + 6
        draw_text(self.screen, f"{loc.icon}  {loc.name}",
                  self.font_md, TEXT_ACCENT, panel.x + 8, y,
                  max_width=panel.width - 12)
        y += 20
        draw_text(self.screen, f"X: {loc.x:.0f}m", self.font_sm, TEXT_DIM,
                  panel.x + 8, y)
        y += 16
        draw_text(self.screen, f"Y: {loc.y:.0f}m", self.font_sm, TEXT_DIM,
                  panel.x + 8, y)
        y += 16
        # count citizens currently here
        count = sum(1 for c in self.world.citizens
                    if abs(c.x - loc.x) < 5 and abs(c.y - loc.y) < 5)
        draw_text(self.screen, f"Present: {count} citizen(s)",
                  self.font_sm, GREEN_ACCENT, panel.x + 8, y)

    # --- status bar ----------------------------------------------------------

    def _draw_status_bar(self):
        status_rect = self._get_status_rect()
        pygame.draw.rect(self.screen, PANEL_BG, status_rect)
        pygame.draw.line(self.screen, PANEL_BORDER,
                         (0, status_rect.y), (status_rect.right, status_rect.y))

        n_citizens = len(self.world.citizens)
        n_locs = len(self.world.locations)
        info = (f"Citizens: {n_citizens}   Locations: {n_locs}   "
                f"{'● RUNNING' if self.sim_running else '⏸ PAUSED'}   "
                f"Step: {self.world.elapsed_minutes}")
        draw_text(self.screen, info, self.font_sm, TEXT_DIM,
                  8, status_rect.y + 7)

        # hint on the right
        hint = "Space: play/pause   →: step   Ctrl+O: open   Ctrl+S: save"
        draw_text(self.screen, hint, self.font_sm, TEXT_DIM,
                  status_rect.right - 8, status_rect.y + 7, anchor="topright")

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _toggle_sim(self):
        if not self.world.citizens and not self.sim_running:
            self._status_msg = "Load a world first."
            return
        self.sim_running = not self.sim_running
        self._step_accum = 0.0

    def _open_file(self):
        self.sim_running = False
        path = filedialog.askopenfilename(
            title="Open World State",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            parent=self._tk_root,
        )
        if path:
            try:
                self.world.load(path)
                self.selected_citizen_idx = None
                self.selected_location_name = None
                self.citizen_scroll = 0
                self.location_scroll = 0
                self._status_msg = f"Loaded: {os.path.basename(path)}"
            except Exception as e:
                self._status_msg = f"Error loading file: {e}"

    def _save_file(self):
        self.sim_running = False
        path = filedialog.asksaveasfilename(
            title="Save World State",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            parent=self._tk_root,
        )
        if path:
            try:
                self.world.save(path)
                self._status_msg = f"Saved: {os.path.basename(path)}"
            except Exception as e:
                self._status_msg = f"Error saving file: {e}"


import math

if __name__ == "__main__":
    App().run()
