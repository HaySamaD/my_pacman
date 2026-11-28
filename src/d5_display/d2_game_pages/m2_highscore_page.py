"""Renders the polished Top 10 highscores leaderboard screen."""

from typing import Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import Rgb
from ...d4_parsing_highscores import HigherScore
from .. import Printer


class HighscoresPage:
    """Handles rendering top player scores and Back to Menu button."""

    def __init__(
        self,
        highscores: HigherScore,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        p: Printer,
        resolution: Tuple[int, int] = (1920, 1080),
    ) -> None:
        """Initialize highscores page with data source and fonts."""
        self.highscores: HigherScore = highscores
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.width, self.height = resolution
        self.pos: int = 1
        self._hovered: bool = False
        self._small_font: font.Font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )
        self.back_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._build_layout()

    def _build_layout(self) -> None:
        """Compute responsive button geometry."""
        btn_w = max(230, min(340, int(self.width * 0.22)))
        btn_h = max(44, min(62, int(self.height * 0.058)))
        self.back_rect = pygame.Rect(
            (self.width - btn_w) // 2,
            int(self.height * 0.86),
            btn_w,
            btn_h,
        )

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Update screen, fonts, and button layout on resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._small_font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )
        self._build_layout()

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Update hover highlight for Back to Menu button."""
        self._hovered = self.back_rect.collidepoint(pos)

    def is_back_clicked(self, pos: Tuple[int, int]) -> bool:
        """Return True if Back to Menu button was clicked."""
        return self.back_rect.collidepoint(pos)

    def print_highscores_page(self) -> None:
        """Render the top 10 leaderboard card and Back to Menu button."""
        self.screen.fill(Rgb.BLACK)
        self.p.print_title("HIGHSCORES", Rgb.PINK, None, y_ratio=0.06)

        card_w = max(420, min(760, int(self.width * 0.52)))
        card_x = (self.width - card_w) // 2
        card_y = int(self.height * 0.21)
        card_h = int(self.height * 0.60)
        card_rect = pygame.Rect(card_x, card_y, card_w, card_h)
        pygame.draw.rect(
            self.screen, Rgb.PANEL_BG, card_rect, border_radius=14
        )
        pygame.draw.rect(
            self.screen, Rgb.BORDER_BLUE, card_rect, width=2, border_radius=14
        )

        hdr_y = card_y + 16
        col_rank = card_x + 32
        col_name = card_x + max(110, int(card_w * 0.22))
        col_score = card_x + card_w - 36
        for lbl, x_pos, align_right in (
            ("RANK", col_rank, False),
            ("PLAYER", col_name, False),
            ("SCORE", col_score, True),
        ):
            s = self.p.render_cached(self._small_font, lbl, Rgb.CYAN, None)
            dx = x_pos - s.get_width() if align_right else x_pos
            self.screen.blit(s, (dx, hdr_y))
        pygame.draw.line(
            self.screen,
            Rgb.BORDER_BLUE,
            (card_x + 22, hdr_y + 30),
            (card_x + card_w - 22, hdr_y + 30),
            width=1,
        )

        scores = self.highscores.top_10_scores
        if not scores:
            empty = self.p.render_cached(
                self.content_font,
                "No highscores recorded yet!",
                Rgb.MUTED,
                None,
            )
            self.screen.blit(
                empty,
                (
                    card_rect.centerx - empty.get_width() // 2,
                    card_rect.centery - empty.get_height() // 2,
                ),
            )
        else:
            row_start = hdr_y + 42
            row_step = max(24, (card_h - 68) // 10)
            rank_colors = {0: Rgb.GOLD, 1: Rgb.SILVER, 2: Rgb.BRONZE}
            for idx, entry in enumerate(scores):
                ry = row_start + idx * row_step
                col = rank_colors.get(idx, Rgb.WHITE)
                r_surf = self.p.render_cached(
                    self.content_font, f"#{idx + 1}", col, None
                )
                n_surf = self.p.render_cached(
                    self.content_font, entry.name, col, None
                )
                s_surf = self.p.render_cached(
                    self.content_font, f"{entry.score:,}", col, None
                )
                self.screen.blit(r_surf, (col_rank, ry))
                self.screen.blit(n_surf, (col_name, ry))
                self.screen.blit(s_surf, (col_score - s_surf.get_width(), ry))

        active = self._hovered or self.pos == 1
        pygame.draw.rect(
            self.screen,
            Rgb.PANEL_ALT if active else Rgb.PANEL_BG,
            self.back_rect,
            border_radius=10,
        )
        pygame.draw.rect(
            self.screen,
            Rgb.GREEN if active else Rgb.BORDER_BLUE,
            self.back_rect,
            width=2,
            border_radius=10,
        )
        b_surf = self.p.render_cached(
            self.content_font,
            "Back to Menu [ESC]",
            Rgb.GREEN if active else Rgb.WHITE,
            None,
        )
        self.screen.blit(
            b_surf,
            (
                self.back_rect.centerx - b_surf.get_width() // 2,
                self.back_rect.centery - b_surf.get_height() // 2,
            ),
        )
