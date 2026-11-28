"""Floating Cheat Mode panel with [H] hide/show & [G] Ghost AI visualizer."""

from typing import Dict, List, Optional, Tuple

import pygame

from ...d1_helpers import Rgb


class CheatController:
    """Manages cheat toggles, [H] panel visibility, [G] AI paths, & [V]."""

    ACTION_NONE = "NONE"
    ACTION_SKIP_LEVEL = "SKIP_LEVEL"
    ACTION_ADD_SCORE = "ADD_SCORE"
    ACTION_REFILL_TIME = "REFILL_TIME"
    ACTION_SPEED_BOOST = "SPEED_BOOST"
    SPEED_LEVELS: Tuple[float, ...] = (1.0, 1.5, 2.0)

    def __init__(self) -> None:
        """Initialize cheat flags, panel visibility, and cached layout."""
        self.is_enabled: bool = False
        self.panel_visible: bool = False
        self.invinc_mode: bool = False
        self.show_ai_paths: bool = False
        self.speed_index: int = 0
        self._hovered_id: Optional[str] = None
        self._button_rects: Dict[str, pygame.Rect] = {}
        self._panel_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._cached_dims: Optional[Tuple[int, int]] = None
        self._bg_surf: Optional[pygame.Surface] = None
        self._title_font: Optional[pygame.font.Font] = None
        self._row_font: Optional[pygame.font.Font] = None
        self._hint_font: Optional[pygame.font.Font] = None

    @property
    def speed_multiplier(self) -> float:
        """Return active player speed multiplier (1.0x, 1.5x, or 2.0x)."""
        return self.SPEED_LEVELS[self.speed_index]

    def cycle_speed(self) -> float:
        """Cycle player speed multiplier and return the new value."""
        self.speed_index = (self.speed_index + 1) % len(self.SPEED_LEVELS)
        return self.speed_multiplier

    def toggle_panel_visibility(self) -> None:
        """Hide or show floating cheat panel while keeping cheats active."""
        if self.is_enabled:
            self.panel_visible = not self.panel_visible
            self._hovered_id = None

    def reset(self) -> None:
        """Disable cheat flags and reset speed boost cleanly."""
        self.is_enabled = False
        self.panel_visible = False
        self.invinc_mode = False
        self.show_ai_paths = False
        self.speed_index = 0
        self._hovered_id = None

    def handle_key(self, key: int) -> bool:
        """Process cheat keys; return True if level skip is triggered."""
        action = self.handle_key_action(key)
        return action == self.ACTION_SKIP_LEVEL

    def handle_key_action(
        self,
        key: int,
        toggle_key: int = pygame.K_c,
        hide_key: int = pygame.K_h,
    ) -> str:
        """Process cheat keys ([V] speed, [G] AI paths, [H] hide/show)."""
        if key == toggle_key:
            self.is_enabled = not self.is_enabled
            if not self.is_enabled:
                self.reset()
                return self.ACTION_SPEED_BOOST
            self.panel_visible = True
            return self.ACTION_NONE
        if not self.is_enabled:
            return self.ACTION_NONE
        if key == hide_key:
            self.toggle_panel_visibility()
            return self.ACTION_NONE
        if key == pygame.K_i:
            self.invinc_mode = not self.invinc_mode
        elif key == pygame.K_g:
            self.show_ai_paths = not self.show_ai_paths
        elif key == pygame.K_n:
            return self.ACTION_SKIP_LEVEL
        elif key in (
            pygame.K_p,
            pygame.K_PLUS,
            pygame.K_KP_PLUS,
            pygame.K_EQUALS,
        ):
            return self.ACTION_ADD_SCORE
        elif key == pygame.K_t:
            return self.ACTION_REFILL_TIME
        elif key == pygame.K_v:
            self.cycle_speed()
            return self.ACTION_SPEED_BOOST
        return self.ACTION_NONE

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Track hovered button inside the floating cheat panel."""
        if not self.is_enabled or not self.panel_visible:
            self._hovered_id = None
            return
        self._hovered_id = None
        for btn_id, rect in self._button_rects.items():
            if rect.collidepoint(pos):
                self._hovered_id = btn_id
                break

    def handle_mouse_click(self, pos: Tuple[int, int]) -> Tuple[bool, str]:
        """Handle mouse clicks on cheat panel buttons."""
        if not self.is_enabled or not self.panel_visible:
            return False, self.ACTION_NONE
        for btn_id, rect in self._button_rects.items():
            if rect.collidepoint(pos):
                if btn_id == "hide":
                    self.toggle_panel_visibility()
                    return True, self.ACTION_NONE
                if btn_id == "invinc":
                    self.invinc_mode = not self.invinc_mode
                    return True, self.ACTION_NONE
                if btn_id == "aipath":
                    self.show_ai_paths = not self.show_ai_paths
                    return True, self.ACTION_NONE
                if btn_id == "speed":
                    self.cycle_speed()
                    return True, self.ACTION_SPEED_BOOST
                if btn_id == "skip":
                    return True, self.ACTION_SKIP_LEVEL
                if btn_id == "score":
                    return True, self.ACTION_ADD_SCORE
                if btn_id == "time":
                    return True, self.ACTION_REFILL_TIME
                if btn_id == "close":
                    self.reset()
                    return True, self.ACTION_SPEED_BOOST
        if self._panel_rect.collidepoint(pos):
            return True, self.ACTION_NONE
        return False, self.ACTION_NONE

    def _ensure_assets(self, screen_w: int, screen_h: int) -> None:
        """Cache panel dimensions, translucent background, and fonts."""
        dims = (screen_w, screen_h)
        if self._cached_dims == dims and self._bg_surf is not None:
            return
        self._cached_dims = dims
        panel_w = max(254, min(322, int(screen_w * 0.22)))
        panel_h = max(264, min(312, int(screen_h * 0.35)))
        hud_h = max(68, int(screen_h * 0.082))
        margin = max(10, int(screen_w * 0.01))
        px = screen_w - panel_w - margin
        py = hud_h + margin
        self._panel_rect = pygame.Rect(px, py, panel_w, panel_h)

        bg = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        pygame.draw.rect(
            bg, (14, 18, 32, 232), (0, 0, panel_w, panel_h), border_radius=12
        )
        pygame.draw.rect(
            bg, Rgb.GOLD, (0, 0, panel_w, panel_h), width=2, border_radius=12
        )
        pygame.draw.line(
            bg, (60, 82, 130, 220), (12, 38), (panel_w - 12, 38), width=1
        )
        self._bg_surf = bg

        self._title_font = pygame.font.Font(
            None, max(20, int(panel_h * 0.078))
        )
        self._row_font = pygame.font.Font(None, max(17, int(panel_h * 0.066)))
        self._hint_font = pygame.font.Font(None, max(15, int(panel_h * 0.056)))

    def render(self, screen: pygame.Surface) -> None:
        """Render the floating Cheat Mode card when enabled & visible."""
        if not self.is_enabled or not self.panel_visible:
            return
        self._ensure_assets(screen.get_width(), screen.get_height())
        if (
            self._bg_surf is None
            or self._title_font is None
            or self._row_font is None
            or self._hint_font is None
        ):
            return

        rect = self._panel_rect
        screen.blit(self._bg_surf, rect.topleft)

        title_surf = self._title_font.render("CHEAT MODE", True, Rgb.GOLD)
        screen.blit(title_surf, (rect.x + 12, rect.y + 10))

        self._button_rects.clear()
        hide_surf = self._hint_font.render("[_] Hide [H]", True, Rgb.CYAN)
        hw = hide_surf.get_width() + 12
        hide_rect = pygame.Rect(rect.right - hw - 10, rect.y + 8, hw, 22)
        self._button_rects["hide"] = hide_rect
        h_hov = self._hovered_id == "hide"
        pygame.draw.rect(
            screen,
            (40, 52, 82) if h_hov else (24, 30, 48),
            hide_rect,
            border_radius=6,
        )
        pygame.draw.rect(
            screen, Rgb.CYAN, hide_rect, width=1, border_radius=6
        )
        screen.blit(
            hide_surf,
            (
                hide_rect.centerx - hide_surf.get_width() // 2,
                hide_rect.centery - hide_surf.get_height() // 2,
            ),
        )

        inv_state = "ON" if self.invinc_mode else "OFF"
        inv_color = Rgb.SUCCESS if self.invinc_mode else Rgb.MUTED
        ai_state = "ON" if self.show_ai_paths else "OFF"
        ai_color = Rgb.CYAN if self.show_ai_paths else Rgb.MUTED
        spd_val = f"{self.speed_multiplier:.1f}x"
        spd_col = (
            Rgb.GOLD
            if self.speed_multiplier >= 2.0
            else (Rgb.CYAN if self.speed_multiplier > 1.0 else Rgb.MUTED)
        )
        rows: List[Tuple[str, str, str, str, Tuple[int, int, int]]] = [
            ("invinc", "I", "Invincibility", inv_state, inv_color),
            ("aipath", "G", "AI Paths", ai_state, ai_color),
            ("speed", "V", "Speed Boost", spd_val, spd_col),
            ("skip", "N", "Skip Level", "NEXT", Rgb.CYAN),
            ("score", "P", "Score Boost", "+500", Rgb.GOLD),
            ("time", "T", "Refill Timer", "MAX", Rgb.PINK),
            ("close", "C", "Disable Cheats", "OFF", Rgb.DANGER),
        ]

        btn_x = rect.x + 10
        btn_w = rect.width - 20
        top_y = rect.y + 44
        avail_h = rect.height - 50
        row_step = max(25, avail_h // len(rows))
        btn_h = row_step - 4

        for idx, (btn_id, keycap, label, value, val_color) in enumerate(rows):
            by = top_y + idx * row_step
            brect = pygame.Rect(btn_x, by, btn_w, btn_h)
            self._button_rects[btn_id] = brect
            hovered = self._hovered_id == btn_id
            fill_col = (40, 52, 82) if hovered else (24, 30, 48)
            border_col = Rgb.CYAN if hovered else (52, 68, 106)
            pygame.draw.rect(screen, fill_col, brect, border_radius=7)
            pygame.draw.rect(
                screen, border_col, brect, width=1, border_radius=7
            )

            cap_w = max(22, int(btn_h * 0.92))
            cap_rect = pygame.Rect(brect.x + 6, by + 3, cap_w, btn_h - 6)
            pygame.draw.rect(screen, (14, 18, 30), cap_rect, border_radius=5)
            pygame.draw.rect(
                screen, val_color, cap_rect, width=1, border_radius=5
            )
            ksurf = self._hint_font.render(keycap, True, val_color)
            screen.blit(
                ksurf,
                (
                    cap_rect.centerx - ksurf.get_width() // 2,
                    cap_rect.centery - ksurf.get_height() // 2,
                ),
            )

            lbl_surf = self._row_font.render(label, True, Rgb.WHITE)
            screen.blit(
                lbl_surf,
                (
                    cap_rect.right + 8,
                    by + (btn_h - lbl_surf.get_height()) // 2,
                ),
            )

            pill_surf = self._hint_font.render(value, True, val_color)
            pw = pill_surf.get_width() + 12
            ph = max(17, btn_h - 6)
            prect = pygame.Rect(
                brect.right - pw - 6, by + (btn_h - ph) // 2, pw, ph
            )
            pygame.draw.rect(screen, (14, 18, 30), prect, border_radius=5)
            screen.blit(
                pill_surf,
                (
                    prect.centerx - pill_surf.get_width() // 2,
                    prect.centery - pill_surf.get_height() // 2,
                ),
            )
