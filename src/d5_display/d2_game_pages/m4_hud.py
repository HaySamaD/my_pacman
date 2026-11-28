"""Structured, cached two-row arcade Heads-Up Display (HUD)."""

from typing import Optional, Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import Rgb, resolve_asset_path
from ...d2_classes import GameState
from .. import Printer


class HUD:
    """Displays score, life icons, level, dash/power bars, mode, mission."""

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
        """Initialize HUD layout metrics, cached backdrop, and life icon."""
        self.game_state: GameState = game_state
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.width, self.height = resolution
        self.total_levels: int = total_levels
        self.hud_height: int = 68
        self._hud_font: font.Font = pygame.font.Font(None, 26)
        self._badge_font: font.Font = pygame.font.Font(None, 20)
        self._bg_surf: Optional[Surface] = None
        self.cheat_badge_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        raw_life = pygame.image.load(
            resolve_asset_path("pacman", "pacman_right_open.png")
        )
        if pygame.display.get_surface() is not None:
            raw_life = raw_life.convert_alpha()
        self._raw_life_icon: Surface = raw_life
        self._life_icon: Surface = raw_life
        self._rebuild_assets()

    def _rebuild_assets(self) -> None:
        """Recompute HUD height, fonts, cached background, and life icon."""
        self.hud_height = max(68, int(self.height * 0.082))
        self._hud_font = pygame.font.Font(
            None, max(19, min(30, int(self.hud_height * 0.36)))
        )
        self._badge_font = pygame.font.Font(
            None, max(15, min(21, int(self.hud_height * 0.27)))
        )
        icon_sz = max(14, min(22, int(self.hud_height * 0.28)))
        self._life_icon = pygame.transform.smoothscale(
            self._raw_life_icon, (icon_sz, icon_sz)
        )

        bg = pygame.Surface((self.width, self.hud_height))
        if pygame.display.get_surface() is not None:
            bg = bg.convert()
        bg.fill(Rgb.HUD_BG)
        sub_y = int(self.hud_height * 0.54)
        pygame.draw.rect(
            bg, Rgb.PANEL_BG, (0, sub_y, self.width, self.hud_height - sub_y)
        )
        pygame.draw.line(
            bg, (42, 56, 92), (0, sub_y), (self.width, sub_y), width=1
        )
        pygame.draw.line(
            bg,
            Rgb.BORDER_BLUE,
            (0, self.hud_height - 2),
            (self.width, self.hud_height - 2),
            width=2,
        )
        self._bg_surf = bg

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Adapt HUD bar geometry, fonts, and cached assets on resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._rebuild_assets()

    def _draw_badge(
        self,
        x_right: int,
        text: str,
        bg_col: Tuple[int, int, int],
        fg_col: Tuple[int, int, int],
        y_center: int,
        border_col: Optional[Tuple[int, int, int]] = None,
    ) -> int:
        """Draw a right-aligned pill badge and return updated x_right."""
        surf = self.p.render_cached(self._badge_font, text, fg_col, None)
        pad_x = 8
        bw = surf.get_width() + pad_x * 2
        bh = max(18, int(self.hud_height * 0.34))
        bx = x_right - bw
        by = y_center - bh // 2
        pygame.draw.rect(
            self.screen, bg_col, (bx, by, bw, bh), border_radius=6
        )
        if border_col is not None:
            pygame.draw.rect(
                self.screen, border_col, (bx, by, bw, bh), width=1,
                border_radius=6,
            )
        self.screen.blit(
            surf, (bx + pad_x, by + (bh - surf.get_height()) // 2)
        )
        return bx - 6

    def _draw_gauge(
        self,
        x_right: int,
        y_center: int,
        ratio: float,
        label: str,
        fill_col: Tuple[int, int, int],
        glow_border: Optional[Tuple[int, int, int]] = None,
    ) -> int:
        """Render a compact progress bar pill and return updated x_right."""
        bar_w = max(76, min(116, int(self.width * 0.088)))
        bar_h = max(18, int(self.hud_height * 0.34))
        bx = x_right - bar_w
        by = y_center - bar_h // 2
        pygame.draw.rect(
            self.screen, Rgb.PANEL_BG, (bx, by, bar_w, bar_h), border_radius=6
        )
        clamped = max(0.0, min(1.0, ratio))
        fill_w = int((bar_w - 4) * clamped)
        if fill_w > 0:
            pygame.draw.rect(
                self.screen,
                fill_col,
                (bx + 2, by + 2, fill_w, bar_h - 4),
                border_radius=4,
            )
        if glow_border is not None:
            pygame.draw.rect(
                self.screen,
                glow_border,
                (bx, by, bar_w, bar_h),
                width=1,
                border_radius=6,
            )
        txt_col = Rgb.BLACK if clamped >= 0.65 else Rgb.WHITE
        surf = self.p.render_cached(self._badge_font, label, txt_col, None)
        self.screen.blit(
            surf,
            (
                bx + (bar_w - surf.get_width()) // 2,
                by + (bar_h - surf.get_height()) // 2,
            ),
        )
        return bx - 6

    def print_hud(
        self,
        cheat_enabled: bool = False,
        cheat_panel_visible: bool = False,
        invincible: bool = False,
        frightened_sec: int = 0,
        speed_multiplier: float = 1.0,
        zone_seconds: Optional[int] = None,
        zone_warning: bool = False,
        difficulty_name: str = "",
        difficulty_color: Tuple[int, int, int] = Rgb.CYAN,
        dash_ratio: float = 1.0,
        dash_active: bool = False,
        power_ratio: float = 0.0,
        shield_active: bool = False,
        freeze_sec: int = 0,
        magnet_sec: int = 0,
        mode_text: str = "",
        mission_text: str = "",
        mission_color: Tuple[int, int, int] = Rgb.SILVER,
    ) -> None:
        """Render framed 2-row HUD with gauges, icons, mode, and mission."""
        if self._bg_surf is not None:
            self.screen.blit(self._bg_surf, (0, 0))
        else:
            self.screen.fill(Rgb.HUD_BG)

        top_cy = int(self.hud_height * 0.27)
        bot_cy = int(self.hud_height * 0.76)

        score = self.game_state.score
        lives = max(0, self.game_state.lives)
        level = self.game_state.level
        time_left = max(0, self.game_state.time_left)
        if time_left <= 10:
            blink = (pygame.time.get_ticks() // 220) % 2 == 0
            time_col = Rgb.DANGER if blink else Rgb.ORANGE
        elif time_left <= 20:
            time_col = Rgb.YELLOW
        else:
            time_col = Rgb.WHITE

        lvl_lbl = (
            f"ENDLESS {level}"
            if self.game_state.endless_mode
            else f"LVL {level}/{self.total_levels}"
        )
        mult = self.game_state.score_multiplier
        score_lbl = (
            f"SCORE {score:,} ({mult:.1f}x)"
            if mult > 1.01
            else f"SCORE {score:,}"
        )

        x_cur = max(10, int(self.width * 0.012))
        gap = max(12, int(self.width * 0.015))

        s_surf = self.p.render_cached(self._hud_font, score_lbl, Rgb.GOLD)
        self.screen.blit(s_surf, (x_cur, top_cy - s_surf.get_height() // 2))
        x_cur += s_surf.get_width() + gap

        # Mini Pac-Man life icons
        icon_w = self._life_icon.get_width()
        shown_icons = min(lives, 4)
        for i in range(shown_icons):
            self.screen.blit(
                self._life_icon,
                (x_cur + i * (icon_w + 3), top_cy - icon_w // 2),
            )
        if lives == 0:
            z_surf = self.p.render_cached(self._hud_font, "0", Rgb.DANGER)
            self.screen.blit(
                z_surf, (x_cur, top_cy - z_surf.get_height() // 2)
            )
            x_cur += z_surf.get_width() + gap
        else:
            x_cur += shown_icons * (icon_w + 3)
            if lives > 4:
                extra = self.p.render_cached(
                    self._badge_font, f"+{lives - 4}", Rgb.CYAN
                )
                self.screen.blit(
                    extra, (x_cur + 2, top_cy - extra.get_height() // 2)
                )
                x_cur += extra.get_width() + 4
            x_cur += gap

        l_surf = self.p.render_cached(self._hud_font, lvl_lbl, Rgb.WHITE)
        self.screen.blit(l_surf, (x_cur, top_cy - l_surf.get_height() // 2))
        x_cur += l_surf.get_width() + gap

        t_surf = self.p.render_cached(
            self._hud_font, f"TIME {time_left}s", time_col
        )
        self.screen.blit(t_surf, (x_cur, top_cy - t_surf.get_height() // 2))

        rx = self.width - max(10, int(self.width * 0.012))
        self.cheat_badge_rect = pygame.Rect(0, 0, 0, 0)
        if cheat_enabled:
            c_lbl = (
                "CHEAT [H:Hide]"
                if cheat_panel_visible
                else "CHEAT ON [H:Show]"
            )
            c_bg = Rgb.GOLD if cheat_panel_visible else Rgb.PANEL_ALT
            c_fg = Rgb.BLACK if cheat_panel_visible else Rgb.GOLD
            new_rx = self._draw_badge(
                rx, c_lbl, c_bg, c_fg, top_cy, border_col=Rgb.GOLD
            )
            self.cheat_badge_rect = pygame.Rect(
                new_rx + 6,
                top_cy - max(18, int(self.hud_height * 0.34)) // 2,
                rx - (new_rx + 6),
                max(18, int(self.hud_height * 0.34)),
            )
            rx = new_rx
            if speed_multiplier > 1.0:
                rx = self._draw_badge(
                    rx, f"{speed_multiplier:.1f}x", Rgb.CYAN, Rgb.BLACK, top_cy
                )
            if invincible:
                rx = self._draw_badge(
                    rx, "INVINC", Rgb.SUCCESS, Rgb.BLACK, top_cy
                )

        dash_col = (
            Rgb.GOLD
            if dash_active
            else (Rgb.SUCCESS if dash_ratio >= 0.99 else Rgb.CYAN)
        )
        dash_lbl = (
            "DASH!"
            if dash_active
            else ("DASH READY" if dash_ratio >= 0.99 else "DASH...")
        )
        rx = self._draw_gauge(
            rx,
            top_cy,
            dash_ratio,
            dash_lbl,
            dash_col,
            glow_border=Rgb.SUCCESS if dash_ratio >= 0.99 else None,
        )

        if frightened_sec > 0:
            p_ratio = power_ratio if power_ratio > 0.0 else 0.5
            rx = self._draw_gauge(
                rx,
                top_cy,
                p_ratio,
                f"PWR {frightened_sec}s",
                Rgb.BORDER_BLUE,
                glow_border=Rgb.CYAN,
            )

        if shield_active:
            rx = self._draw_badge(
                rx, "SHIELD ACTIVE", Rgb.PANEL_ALT, Rgb.CYAN, top_cy, Rgb.CYAN
            )
        if freeze_sec > 0:
            rx = self._draw_badge(
                rx, f"FREEZE {freeze_sec}s", Rgb.BORDER_BLUE, Rgb.WHITE, top_cy
            )
        if magnet_sec > 0:
            rx = self._draw_badge(
                rx, f"MAGNET {magnet_sec}s", Rgb.PANEL_ALT, Rgb.PINK, top_cy,
                Rgb.PINK,
            )

        if zone_seconds is not None:
            z_lbl = (
                f"ZONE {zone_seconds}s" if zone_seconds > 0 else "ZONE CORE"
            )
            if zone_warning:
                blink = (pygame.time.get_ticks() // 200) % 2 == 0
                z_bg = Rgb.DANGER if blink else Rgb.ORANGE
                z_fg = Rgb.BLACK
            else:
                z_bg = Rgb.PANEL_ALT
                z_fg = Rgb.ORANGE
            self._draw_badge(rx, z_lbl, z_bg, z_fg, top_cy, Rgb.ORANGE)

        # Bottom sub-strip: Win Mode, Side Mission, and Difficulty tag
        bx_left = max(10, int(self.width * 0.012))
        if mode_text:
            msurf = self.p.render_cached(self._badge_font, mode_text, Rgb.CYAN)
            self.screen.blit(
                msurf, (bx_left, bot_cy - msurf.get_height() // 2)
            )
            bx_left += msurf.get_width() + max(16, int(self.width * 0.02))

        if mission_text:
            mis_surf = self.p.render_cached(
                self._badge_font, mission_text, mission_color
            )
            self.screen.blit(
                mis_surf, (bx_left, bot_cy - mis_surf.get_height() // 2)
            )

        if difficulty_name:
            self._draw_badge(
                self.width - max(10, int(self.width * 0.012)),
                difficulty_name.upper(),
                Rgb.PANEL_ALT,
                difficulty_color,
                bot_cy,
                border_col=difficulty_color,
            )
