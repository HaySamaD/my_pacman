"""In-game floating Cheat Mode panel with hotkeys, speed boost, and mouse."""

from typing import Dict, List, Optional, Tuple

import pygame

from ...d1_helpers import Rgb


class CheatController:
    """Manages cheat toggles, speed boost, quick actions, and overlay."""

    ACTION_NONE = "NONE"
    ACTION_SKIP_LEVEL = "SKIP_LEVEL"
    ACTION_ADD_SCORE = "ADD_SCORE"
    ACTION_REFILL_TIME = "REFILL_TIME"
    ACTION_SPEED_BOOST = "SPEED_BOOST"
    SPEED_LEVELS: Tuple[float, ...] = (1.0, 1.5, 2.0)

    def __init__(self) -> None:
        """Initialize cheat flags, cached fonts, and interactive layout."""
        self.is_enabled: bool = False
        self.invinc_mode: bool = False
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

    def reset(self) -> None:
        """Disable cheat flags and reset speed boost cleanly."""
        self.is_enabled = False
        self.invinc_mode = False
        self.speed_index = 0
        self._hovered_id = None

    def handle_key(self, key: int) -> bool:
        """Process cheat keys; return True if level skip is triggered."""
        action = self.handle_key_action(key)
        return action == self.ACTION_SKIP_LEVEL

    def handle_key_action(self, key: int) -> str:
        """Process cheat keys and return semantic action identifier."""
        if key == pygame.K_c:
            self.is_enabled = not self.is_enabled
            if not self.is_enabled:
                self.invinc_mode = False
                self.speed_index = 0
                self._hovered_id = None
                return self.ACTION_SPEED_BOOST
            return self.ACTION_NONE
        if not self.is_enabled:
            return self.ACTION_NONE
        if key == pygame.K_i:
            self.invinc_mode = not self.invinc_mode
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
        elif key == pygame.K_s:
            self.cycle_speed()
            return self.ACTION_SPEED_BOOST
        return self.ACTION_NONE

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Track hovered button inside the floating cheat panel."""
        if not self.is_enabled:
            self._hovered_id = None
            return
        self._hovered_id = None
        for btn_id, rect in self._button_rects.items():
            if rect.collidepoint(pos):
                self._hovered_id = btn_id
                break

    def handle_mouse_click(self, pos: Tuple[int, int]) -> Tuple[bool, str]:
        """Handle mouse clicks on cheat panel buttons."""
        if not self.is_enabled:
            return False, self.ACTION_NONE
        for btn_id, rect in self._button_rects.items():
            if rect.collidepoint(pos):
                if btn_id == "invinc":
                    self.invinc_mode = not self.invinc_mode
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
        panel_w = max(250, min(336, int(screen_w * 0.22)))
        panel_h = max(238, min(286, int(screen_h * 0.30)))
        hud_h = max(56, int(screen_h * 0.065))
        margin = max(12, int(screen_w * 0.012))
        px = screen_w - panel_w - margin
        py = hud_h + margin
        self._panel_rect = pygame.Rect(px, py, panel_w, panel_h)

        bg = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        pygame.draw.rect(
            bg, (16, 20, 34, 222), (0, 0, panel_w, panel_h), border_radius=12
        )
        pygame.draw.rect(
            bg, Rgb.GOLD, (0, 0, panel_w, panel_h), width=2, border_radius=12
        )
        pygame.draw.line(
            bg, (60, 75, 115, 220), (12, 42), (panel_w - 12, 42), width=1
        )
        self._bg_surf = bg

        self._title_font = pygame.font.Font(
            None, max(23, int(panel_h * 0.095))
        )
        self._row_font = pygame.font.Font(None, max(19, int(panel_h * 0.080)))
        self._hint_font = pygame.font.Font(None, max(16, int(panel_h * 0.068)))

    def render(self, screen: pygame.Surface) -> None:
        """Render the floating Cheat Mode window when enabled."""
        if not self.is_enabled:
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
        screen.blit(title_surf, (rect.x + 14, rect.y + 11))

        badge_surf = self._hint_font.render("ON [C]", True, Rgb.BLACK)
        badge_rect = pygame.Rect(
            rect.right - badge_surf.get_width() - 24,
            rect.y + 10,
            badge_surf.get_width() + 12,
            22,
        )
        pygame.draw.rect(screen, Rgb.SUCCESS, badge_rect, border_radius=6)
        screen.blit(
            badge_surf,
            (
                badge_rect.x + 6,
                badge_rect.y
                + (badge_rect.height - badge_surf.get_height()) // 2,
            ),
        )

        inv_state = "ON" if self.invinc_mode else "OFF"
        inv_color = Rgb.SUCCESS if self.invinc_mode else Rgb.MUTED
        spd_val = f"{self.speed_multiplier:.1f}x"
        spd_col = (
            Rgb.GOLD
            if self.speed_multiplier >= 2.0
            else (Rgb.CYAN if self.speed_multiplier > 1.0 else Rgb.MUTED)
        )
        rows: List[Tuple[str, str, str, Tuple[int, int, int]]] = [
            ("invinc", "Invincibility [I]", inv_state, inv_color),
            ("speed", "Speed Boost [S]", spd_val, spd_col),
            ("skip", "Skip Level [N]", "NEXT >", Rgb.CYAN),
            ("score", "Score Boost [P]", "+500", Rgb.GOLD),
            ("time", "Refill Timer [T]", "MAX", Rgb.PINK),
            ("close", "Close Panel [C]", "HIDE", Rgb.DANGER),
        ]

        self._button_rects.clear()
        btn_x = rect.x + 12
        btn_w = rect.width - 24
        top_y = rect.y + 49
        avail_h = rect.height - 56
        row_step = max(26, avail_h // len(rows))
        btn_h = row_step - 4

        for idx, (btn_id, label, value, val_color) in enumerate(rows):
            by = top_y + idx * row_step
            brect = pygame.Rect(btn_x, by, btn_w, btn_h)
            self._button_rects[btn_id] = brect
            hovered = self._hovered_id == btn_id
            fill_col = (44, 56, 88) if hovered else (26, 33, 52)
            border_col = Rgb.CYAN if hovered else (56, 72, 110)
            pygame.draw.rect(screen, fill_col, brect, border_radius=7)
            pygame.draw.rect(
                screen, border_col, brect, width=1, border_radius=7
            )

            lbl_surf = self._row_font.render(label, True, Rgb.WHITE)
            val_surf = self._row_font.render(value, True, val_color)
            ly = by + (btn_h - lbl_surf.get_height()) // 2
            vy = by + (btn_h - val_surf.get_height()) // 2
            screen.blit(lbl_surf, (brect.x + 10, ly))
            screen.blit(
                val_surf, (brect.right - val_surf.get_width() - 10, vy)
            )
