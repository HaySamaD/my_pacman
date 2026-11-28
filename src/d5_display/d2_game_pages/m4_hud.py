"""Renders the crisp, non-overlapping in-game Heads-Up Display (HUD)."""

from typing import Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import Rgb
from ...d2_classes import GameState
from .. import Printer


class HUD:
    """Displays score, lives, level, timer, and active mode badges cleanly."""

    def __init__(
        self,
        game_state: GameState,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        p: Printer,
        resolution: Tuple[int, int],
        total_levels: int = 10,
    ) -> None:
        """Initialize HUD layout metrics and font sizes."""
        self.game_state: GameState = game_state
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.width, self.height = resolution
        self.total_levels: int = total_levels
        self.hud_height: int = 56
        self._hud_font: font.Font = pygame.font.Font(None, 28)
        self._badge_font: font.Font = pygame.font.Font(None, 22)
        self._rebuild_fonts()

    def _rebuild_fonts(self) -> None:
        """Recompute HUD height and proportional font sizes."""
        self.hud_height = max(56, int(self.height * 0.065))
        self._hud_font = pygame.font.Font(
            None, max(22, min(36, int(self.hud_height * 0.56)))
        )
        self._badge_font = pygame.font.Font(
            None, max(16, min(26, int(self.hud_height * 0.40)))
        )

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Adapt HUD bar geometry and fonts to the new window size."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._rebuild_fonts()

    def _draw_badge(
        self,
        x_right: int,
        text: str,
        bg_col: Tuple[int, int, int],
        fg_col: Tuple[int, int, int],
    ) -> int:
        """Draw a right-aligned pill badge and return updated x_right."""
        surf = self.p.render_cached(self._badge_font, text, fg_col, None)
        pad_x = 10
        bw = surf.get_width() + pad_x * 2
        bh = max(24, int(self.hud_height * 0.52))
        bx = x_right - bw
        by = (self.hud_height - bh) // 2
        pygame.draw.rect(
            self.screen, bg_col, (bx, by, bw, bh), border_radius=8
        )
        self.screen.blit(
            surf, (bx + pad_x, by + (bh - surf.get_height()) // 2)
        )
        return bx - 8

    def print_hud(
        self,
        cheat_enabled: bool = False,
        invincible: bool = False,
        frightened_sec: int = 0,
        speed_multiplier: float = 1.0,
    ) -> None:
        """Render top HUD bar with metrics and live status badges."""
        pygame.draw.rect(
            self.screen, Rgb.HUD_BG, (0, 0, self.width, self.hud_height)
        )
        pygame.draw.line(
            self.screen,
            Rgb.BORDER_BLUE,
            (0, self.hud_height - 1),
            (self.width, self.hud_height - 1),
            width=2,
        )

        score = self.game_state.score
        lives = max(0, self.game_state.lives)
        level = self.game_state.level
        time_left = max(0, self.game_state.time_left)
        time_col = (
            Rgb.DANGER
            if time_left <= 10
            else (Rgb.YELLOW if time_left <= 20 else Rgb.WHITE)
        )

        items = [
            (f"SCORE: {score:,}", Rgb.GOLD, 0.02),
            (f"LIVES: {lives}", Rgb.CYAN, 0.19),
            (f"LEVEL: {level}/{self.total_levels}", Rgb.WHITE, 0.34),
            (f"TIME: {time_left}s", time_col, 0.49),
        ]
        for label, col, x_ratio in items:
            surf = self.p.render_cached(self._hud_font, label, col, None)
            x = int(self.width * x_ratio)
            y = (self.hud_height - surf.get_height()) // 2
            self.screen.blit(surf, (x, y))

        if self.width >= 1000:
            lives_end_x = int(self.width * 0.19) + self.p.render_cached(
                self._hud_font, f"LIVES: {lives}", Rgb.CYAN, None
            ).get_width()
            dot_r = max(4, min(7, self.hud_height // 9))
            cy = self.hud_height // 2
            for i in range(min(lives, 4)):
                cx = lives_end_x + 14 + i * (dot_r * 2 + 5)
                pygame.draw.circle(self.screen, Rgb.YELLOW, (cx, cy), dot_r)

        rx = self.width - max(14, int(self.width * 0.015))
        if cheat_enabled:
            rx = self._draw_badge(rx, "CHEAT [C]", Rgb.GOLD, Rgb.BLACK)
            if speed_multiplier > 1.0:
                rx = self._draw_badge(
                    rx, f"{speed_multiplier:.1f}x SPD", Rgb.CYAN, Rgb.BLACK
                )
            if invincible:
                rx = self._draw_badge(rx, "INVINC", Rgb.SUCCESS, Rgb.BLACK)
        else:
            rx = self._draw_badge(
                rx, "[C] Cheats  |  [F11] Full", Rgb.PANEL_ALT, Rgb.MUTED
            )

        if frightened_sec > 0:
            self._draw_badge(
                rx, f"POWER {frightened_sec}s", Rgb.BORDER_BLUE, Rgb.WHITE
            )
