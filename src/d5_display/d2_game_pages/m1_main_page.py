"""Renders the polished arcade main menu interface with mouse & keyboard UI."""

from typing import Any, List, Tuple

import pygame
from pygame import font

from ...d1_helpers import MENU, Rgb
from .. import Printer


class MainPage:
    """Handles rendering, button geometry, and main menu navigation."""

    def __init__(
        self,
        screen: Any,
        title_font: font.Font,
        content_font: font.Font,
        p: Printer,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize main page layout, cached fonts, and button rects."""
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.width, self.height = resolution
        self.pos: int = 0
        self.option_rects: List[pygame.Rect] = []
        self._hint_font: font.Font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )
        self._build_rects()

    def on_resize(
        self,
        screen: Any,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Recalculate button geometry and fonts for new window size."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._hint_font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )
        self._build_rects()

    def _build_rects(self) -> None:
        """Precompute responsive button rectangles for menu items."""
        btn_w = max(280, min(520, int(self.width * 0.34)))
        btn_h = max(40, min(64, int(self.height * 0.066)))
        gap = max(10, int(self.height * 0.017))
        start_y = int(self.height * 0.33)
        bx = (self.width - btn_w) // 2
        self.option_rects = [
            pygame.Rect(bx, start_y + idx * (btn_h + gap), btn_w, btn_h)
            for idx in range(len(MENU))
        ]

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Highlight hovered menu button."""
        for idx, rect in enumerate(self.option_rects):
            if rect.collidepoint(pos):
                self.pos = idx
                break

    def hit_test(self, pos: Tuple[int, int]) -> int:
        """Return index of clicked menu button, or -1 if none."""
        for idx, rect in enumerate(self.option_rects):
            if rect.collidepoint(pos):
                self.pos = idx
                return idx
        return -1

    def print_main_menu(self) -> None:
        """Render classic Pac-Man arcade main menu with interactive buttons."""
        self.screen.fill(Rgb.BLACK)

        bar_w = min(int(self.width * 0.56), 900)
        bar_x = (self.width - bar_w) // 2
        self.p.print_title("PAC-MAN", Rgb.YELLOW, None, y_ratio=0.09)
        pygame.draw.line(
            self.screen,
            Rgb.BORDER_BLUE,
            (bar_x, int(self.height * 0.24)),
            (bar_x + bar_w, int(self.height * 0.24)),
            width=2,
        )
        sub = self.p.render_cached(
            self._hint_font, "ARCADE EDITION", Rgb.CYAN, None
        )
        self.screen.blit(
            sub, ((self.width - sub.get_width()) // 2, int(self.height * 0.26))
        )

        for idx, option_content in enumerate(MENU):
            rect = self.option_rects[idx]
            selected = idx == self.pos
            bg = Rgb.PANEL_ALT if selected else Rgb.PANEL_BG
            border = Rgb.YELLOW if selected else Rgb.BORDER_BLUE
            text_col = Rgb.YELLOW if selected else Rgb.WHITE
            pygame.draw.rect(self.screen, bg, rect, border_radius=12)
            pygame.draw.rect(
                self.screen,
                border,
                rect,
                width=3 if selected else 1,
                border_radius=12,
            )

            label = f">  {option_content}  <" if selected else option_content
            tsurf = self.p.render_cached(
                self.content_font, label, text_col, None
            )
            self.screen.blit(
                tsurf,
                (
                    rect.centerx - tsurf.get_width() // 2,
                    rect.centery - tsurf.get_height() // 2,
                ),
            )

        footer = self.p.render_cached(
            self._hint_font,
            "UP / DOWN or Mouse   •   ENTER / Click   •   F11 Fullscreen",
            Rgb.MUTED,
            None,
        )
        self.screen.blit(
            footer,
            (
                (self.width - footer.get_width()) // 2,
                int(self.height * 0.88),
            ),
        )
