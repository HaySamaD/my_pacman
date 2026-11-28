"""Renders the translucent in-game pause modal overlay."""

from typing import List, Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import PAUSE, Rgb
from ..d1_helpers import Printer


class PausePage:
    """Handles rendering pause modal card, options, and mouse hit-testing."""

    def __init__(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        p: Printer,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize pause page layout and cached dim backdrop."""
        self.screen = screen
        self.title_font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.width, self.height = resolution
        self.pos: int = 0
        self._backdrop: Surface = pygame.Surface(
            (self.width, self.height), pygame.SRCALPHA
        )
        self._hint_font: font.Font = pygame.font.Font(None, 22)
        self.card_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.option_rects: List[pygame.Rect] = []
        self._build_layout()

    def _build_layout(self) -> None:
        """Compute responsive modal backdrop, card, and option rects."""
        self._backdrop = pygame.Surface(
            (self.width, self.height), pygame.SRCALPHA
        )
        self._backdrop.fill((8, 10, 18, 175))
        self._hint_font = pygame.font.Font(
            None, max(19, int(self.height * 0.023))
        )

        card_w = max(340, min(520, int(self.width * 0.34)))
        card_h = max(290, min(420, int(self.height * 0.42)))
        self.card_rect = pygame.Rect(
            (self.width - card_w) // 2,
            (self.height - card_h) // 2,
            card_w,
            card_h,
        )
        btn_w = card_w - 64
        btn_h = max(40, int(card_h * 0.145))
        btn_x = self.card_rect.x + 32
        btn_y0 = self.card_rect.y + int(card_h * 0.31)
        self.option_rects = [
            pygame.Rect(btn_x, btn_y0 + idx * (btn_h + 12), btn_w, btn_h)
            for idx in range(len(PAUSE))
        ]

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Reflow pause modal layout on window resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._build_layout()

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Highlight hovered pause option."""
        for idx, rect in enumerate(self.option_rects):
            if rect.collidepoint(pos):
                self.pos = idx
                break

    def hit_test(self, pos: Tuple[int, int]) -> int:
        """Return clicked pause option index or -1."""
        for idx, rect in enumerate(self.option_rects):
            if rect.collidepoint(pos):
                self.pos = idx
                return idx
        return -1

    def print_pause_page(self) -> None:
        """Render translucent backdrop, centered modal card, and options."""
        self.screen.blit(self._backdrop, (0, 0))
        pygame.draw.rect(
            self.screen, Rgb.PANEL_BG, self.card_rect, border_radius=16
        )
        pygame.draw.rect(
            self.screen, Rgb.GREEN, self.card_rect, width=2, border_radius=16
        )

        t_surf = self.p.render_cached(
            self.title_font, "PAUSED", Rgb.GREEN, None
        )
        self.screen.blit(
            t_surf,
            (
                self.card_rect.centerx - t_surf.get_width() // 2,
                self.card_rect.y + 22,
            ),
        )

        for idx, option in enumerate(PAUSE):
            rect = self.option_rects[idx]
            selected = idx == self.pos
            pygame.draw.rect(
                self.screen,
                Rgb.PANEL_ALT if selected else Rgb.HUD_BG,
                rect,
                border_radius=10,
            )
            pygame.draw.rect(
                self.screen,
                Rgb.YELLOW if selected else Rgb.BORDER_BLUE,
                rect,
                width=2 if selected else 1,
                border_radius=10,
            )
            label = f">  {option}  <" if selected else option
            lbl_surf = self.p.render_cached(
                self.content_font,
                label,
                Rgb.YELLOW if selected else Rgb.WHITE,
                None,
            )
            self.screen.blit(
                lbl_surf,
                (
                    rect.centerx - lbl_surf.get_width() // 2,
                    rect.centery - lbl_surf.get_height() // 2,
                ),
            )

        hint = self.p.render_cached(
            self._hint_font, "ESC to Resume immediately", Rgb.MUTED, None
        )
        self.screen.blit(
            hint,
            (
                self.card_rect.centerx - hint.get_width() // 2,
                self.card_rect.bottom - 32,
            ),
        )
