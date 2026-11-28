"""Renders the 6-tier Difficulty Selection Screen with live stat preview."""

from typing import List, Optional, Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import Rgb
from ...d2_classes import (
    Config,
    DIFFICULTY_PROFILES,
    DifficultyProfile,
)
from ..d1_helpers import Printer


class DifficultySelectPage:
    """Interactive 6-tier difficulty selector with live modifier preview."""

    ACTION_NONE: str = "NONE"
    ACTION_LAUNCH: str = "LAUNCH"
    ACTION_BACK: str = "BACK"

    def __init__(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        p: Printer,
        config: Config,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize difficulty cards, preview geometry, and fonts."""
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.config: Config = config
        self.width, self.height = resolution
        self.pos: int = 2  # Default to Respectable (Normal)
        self.tier_rects: List[pygame.Rect] = []
        self.launch_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.back_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._hovered_btn: Optional[str] = None
        self._card_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._hdr_font: font.Font = pygame.font.Font(None, 32)
        self._sub_font: font.Font = pygame.font.Font(None, 22)
        self._row_font: font.Font = pygame.font.Font(None, 24)
        self._hint_font: font.Font = pygame.font.Font(None, 20)
        self._build_layout()

    @property
    def selected_profile(self) -> DifficultyProfile:
        """Return currently highlighted DifficultyProfile."""
        idx = max(0, min(len(DIFFICULTY_PROFILES) - 1, self.pos))
        return DIFFICULTY_PROFILES[idx]

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Recalculate responsive layout and fonts on window resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._build_layout()

    def _build_layout(self) -> None:
        """Compute geometry for tier list, stat card, and action buttons."""
        w, h = self.width, self.height
        self._hdr_font = pygame.font.Font(
            None, max(24, min(40, int(h * 0.042)))
        )
        self._sub_font = pygame.font.Font(
            None, max(17, min(26, int(h * 0.026)))
        )
        self._row_font = pygame.font.Font(
            None, max(18, min(28, int(min(w * 0.019, h * 0.030))))
        )
        self._hint_font = pygame.font.Font(
            None, max(17, min(24, int(h * 0.023)))
        )

        margin_x = max(24, int(w * 0.05))
        gap_x = max(18, int(w * 0.025))
        top_y = int(h * 0.19)
        footer_h = max(66, int(h * 0.105))
        body_h = max(260, h - top_y - footer_h - max(12, int(h * 0.02)))

        list_w = max(230, int((w - 2 * margin_x - gap_x) * 0.43))
        card_w = max(260, (w - 2 * margin_x - gap_x) - list_w)

        tier_count = len(DIFFICULTY_PROFILES)
        row_gap = max(8, int(body_h * 0.024))
        tier_h = max(36, (body_h - row_gap * (tier_count - 1)) // tier_count)

        self.tier_rects = [
            pygame.Rect(
                margin_x,
                top_y + i * (tier_h + row_gap),
                list_w,
                tier_h,
            )
            for i in range(tier_count)
        ]
        self._card_rect = pygame.Rect(
            margin_x + list_w + gap_x,
            top_y,
            card_w,
            body_h,
        )

        btn_w = max(180, min(280, int(w * 0.22)))
        btn_h = max(40, min(54, int(h * 0.056)))
        btn_y = h - footer_h + (footer_h - btn_h) // 2
        btn_gap = max(16, int(w * 0.03))
        total_bw = btn_w * 2 + btn_gap
        start_bx = (w - total_bw) // 2
        self.back_rect = pygame.Rect(start_bx, btn_y, btn_w, btn_h)
        self.launch_rect = pygame.Rect(
            start_bx + btn_w + btn_gap, btn_y, btn_w, btn_h
        )

    def move_selection(self, delta: int) -> None:
        """Move selected difficulty tier up or down with wrap-around."""
        self.pos = (self.pos + delta) % len(DIFFICULTY_PROFILES)

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Update selected tier on hover so preview updates live."""
        self._hovered_btn = None
        for idx, rect in enumerate(self.tier_rects):
            if rect.collidepoint(pos):
                self.pos = idx
                return
        if self.launch_rect.collidepoint(pos):
            self._hovered_btn = self.ACTION_LAUNCH
        elif self.back_rect.collidepoint(pos):
            self._hovered_btn = self.ACTION_BACK

    def handle_mouse_click(self, pos: Tuple[int, int]) -> str:
        """Handle mouse click on tier cards, Launch, or Back buttons."""
        for idx, rect in enumerate(self.tier_rects):
            if rect.collidepoint(pos):
                self.pos = idx
                return self.ACTION_LAUNCH
        if self.launch_rect.collidepoint(pos):
            return self.ACTION_LAUNCH
        if self.back_rect.collidepoint(pos):
            return self.ACTION_BACK
        return self.ACTION_NONE

    def _wrap_text(
        self, text: str, fnt: font.Font, max_w: int
    ) -> List[str]:
        """Wrap tagline text cleanly within card bounds."""
        words = text.split()
        if not words:
            return [""]
        lines: List[str] = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if fnt.size(candidate)[0] <= max_w:
                current = candidate
            else:
                lines.append(current)
                current = word
        lines.append(current)
        return lines

    def _render_stat_preview(self, profile: DifficultyProfile) -> None:
        """Render the Live Stat Preview Card for the highlighted tier."""
        card = self._card_rect
        accent = profile.accent_color
        pygame.draw.rect(self.screen, Rgb.PANEL_BG, card, border_radius=14)
        pygame.draw.rect(
            self.screen, accent, card, width=2, border_radius=14
        )

        pad_x = max(18, int(card.width * 0.05))
        cur_y = card.y + max(14, int(card.height * 0.04))

        hdr = self.p.render_cached(
            self._hdr_font, profile.name.upper(), accent, None
        )
        self.screen.blit(hdr, (card.x + pad_x, cur_y))

        badge_surf = self.p.render_cached(
            self._sub_font, profile.subtitle.upper(), Rgb.BLACK, None
        )
        bw = badge_surf.get_width() + 18
        bh = max(24, badge_surf.get_height() + 8)
        brect = pygame.Rect(card.right - pad_x - bw, cur_y, bw, bh)
        pygame.draw.rect(self.screen, accent, brect, border_radius=8)
        self.screen.blit(
            badge_surf,
            (
                brect.centerx - badge_surf.get_width() // 2,
                brect.centery - badge_surf.get_height() // 2,
            ),
        )

        cur_y += hdr.get_height() + 6
        tagline_lines = self._wrap_text(
            profile.tagline, self._sub_font, card.width - pad_x * 2
        )
        for line in tagline_lines[:2]:
            tsurf = self.p.render_cached(self._sub_font, line, Rgb.MUTED, None)
            self.screen.blit(tsurf, (card.x + pad_x, cur_y))
            cur_y += self._sub_font.get_linesize()

        cur_y += 6
        pygame.draw.line(
            self.screen,
            Rgb.BORDER_BLUE,
            (card.x + pad_x, cur_y),
            (card.right - pad_x, cur_y),
            width=1,
        )
        cur_y += 10

        lives_val = profile.effective_lives(self.config.lives)
        timer_val = profile.effective_level_time(self.config.level_max_time)
        fright_str = (
            f"{profile.frightened_seconds:.1f}s"
            if profile.frightened_seconds > 0
            else "0.0s (N/A)"
        )
        if not profile.super_pacgums_enabled:
            super_str = "DISABLED (0)"
            super_col = Rgb.DANGER
        else:
            lo_pct = int(round(profile.super_pacgum_min_dist_ratio * 100))
            hi_pct = int(round(profile.super_pacgum_max_dist_ratio * 100))
            cnt = max(1, profile.super_pacgum_count)
            super_str = (
                f"{cnt}x every {profile.super_pacgum_spawn_interval:.0f}s "
                f"({lo_pct}-{hi_pct}%)"
            )
            super_col = (
                Rgb.ORANGE
                if not profile.super_pacgum_relocate_on_zone
                else Rgb.GOLD
            )

        if profile.storm_lethal:
            zone_note = (
                "Lethal, Vanish"
                if profile.super_pacgums_enabled
                and not profile.super_pacgum_relocate_on_zone
                else "Lethal"
            )
            storm_str = f"Every {profile.zone_interval:.1f}s ({zone_note})"
        else:
            storm_str = f"Every {profile.zone_interval:.1f}s (Safe, Reloc)"
        storm_col = Rgb.DANGER if profile.storm_lethal else Rgb.CYAN

        stats: List[Tuple[str, str, Tuple[int, int, int]]] = [
            ("Starting Lives", f"{lives_val}", Rgb.CYAN),
            ("Pac-Man Speed", f"{profile.player_speed_mult:.2f}x", Rgb.YELLOW),
            ("Ghost Speed", f"{profile.ghost_speed_mult:.2f}x", accent),
            ("Dash Cooldown", f"{profile.dash_cooldown:.1f}s", Rgb.CYAN),
            ("Frightened Time", fright_str, Rgb.CYAN),
            ("Super-Pacgums", super_str, super_col),
            (
                "Pacgum Density",
                f"{profile.pacgum_density_mult:.2f}x",
                Rgb.GOLD,
            ),
            ("Level Timer", f"{timer_val}s", Rgb.WHITE),
            ("L10 Zone Collapse", storm_str, storm_col),
        ]

        avail_h = max(140, card.bottom - cur_y - 12)
        row_step = max(22, avail_h // len(stats))
        for idx, (lbl, val, v_col) in enumerate(stats):
            ry = cur_y + idx * row_step
            row_rect = pygame.Rect(
                card.x + pad_x - 6,
                ry,
                card.width - pad_x * 2 + 12,
                row_step - 4,
            )
            if idx % 2 == 0:
                pygame.draw.rect(
                    self.screen, Rgb.HUD_BG, row_rect, border_radius=6
                )
            lsurf = self.p.render_cached(
                self._row_font, lbl, Rgb.SILVER, None
            )
            vsurf = self.p.render_cached(self._row_font, val, v_col, None)
            ty = ry + (row_rect.height - lsurf.get_height()) // 2
            self.screen.blit(lsurf, (card.x + pad_x, ty))
            self.screen.blit(
                vsurf, (card.right - pad_x - vsurf.get_width(), ty)
            )

    def print_difficulty_page(self) -> None:
        """Render the 6 difficulty tiers, live preview card, and buttons."""
        self.screen.fill(Rgb.BLACK)
        self.p.print_title(
            "SELECT DIFFICULTY", Rgb.YELLOW, None, y_ratio=0.04
        )
        sub = self.p.render_cached(
            self._sub_font,
            "Choose your challenge tier  •  Ghost AI stays tactical on all",
            Rgb.MUTED,
            None,
        )
        self.screen.blit(
            sub, ((self.width - sub.get_width()) // 2, int(self.height * 0.13))
        )

        for idx, prof in enumerate(DIFFICULTY_PROFILES):
            rect = self.tier_rects[idx]
            selected = idx == self.pos
            bg = Rgb.PANEL_ALT if selected else Rgb.PANEL_BG
            border = prof.accent_color if selected else Rgb.BORDER_BLUE
            pygame.draw.rect(self.screen, bg, rect, border_radius=10)
            pygame.draw.rect(
                self.screen,
                border,
                rect,
                width=3 if selected else 1,
                border_radius=10,
            )

            prefix = "> " if selected else ""
            name_col = prof.accent_color if selected else Rgb.WHITE
            nsurf = self.p.render_cached(
                self._row_font, f"{prefix}{prof.name}", name_col, None
            )
            ssurf = self.p.render_cached(
                self._hint_font, prof.subtitle, prof.accent_color, None
            )
            self.screen.blit(
                nsurf,
                (rect.x + 16, rect.centery - nsurf.get_height() // 2),
            )
            self.screen.blit(
                ssurf,
                (
                    rect.right - ssurf.get_width() - 16,
                    rect.centery - ssurf.get_height() // 2,
                ),
            )

        selected_prof = self.selected_profile
        self._render_stat_preview(selected_prof)

        back_active = self._hovered_btn == self.ACTION_BACK
        pygame.draw.rect(
            self.screen,
            Rgb.PANEL_ALT if back_active else Rgb.PANEL_BG,
            self.back_rect,
            border_radius=10,
        )
        pygame.draw.rect(
            self.screen,
            Rgb.GREEN if back_active else Rgb.BORDER_BLUE,
            self.back_rect,
            width=2,
            border_radius=10,
        )
        bsurf = self.p.render_cached(
            self._row_font,
            "Back [ESC]",
            Rgb.GREEN if back_active else Rgb.WHITE,
            None,
        )
        self.screen.blit(
            bsurf,
            (
                self.back_rect.centerx - bsurf.get_width() // 2,
                self.back_rect.centery - bsurf.get_height() // 2,
            ),
        )

        launch_active = self._hovered_btn == self.ACTION_LAUNCH
        pygame.draw.rect(
            self.screen,
            Rgb.PANEL_ALT if launch_active else Rgb.PANEL_BG,
            self.launch_rect,
            border_radius=10,
        )
        pygame.draw.rect(
            self.screen,
            selected_prof.accent_color,
            self.launch_rect,
            width=3 if launch_active else 2,
            border_radius=10,
        )
        lsurf = self.p.render_cached(
            self._row_font,
            "Start Run [ENTER]",
            selected_prof.accent_color,
            None,
        )
        self.screen.blit(
            lsurf,
            (
                self.launch_rect.centerx - lsurf.get_width() // 2,
                self.launch_rect.centery - lsurf.get_height() // 2,
            ),
        )
