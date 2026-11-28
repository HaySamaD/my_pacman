"""Renders the victory congratulation screen with score summary and entry."""

from typing import Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import Rgb
from ...d2_classes import GameState
from .. import Printer


class WinPage:
    """Handles rendering victory title, score, and name entry card."""

    def __init__(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        game_state: GameState,
        p: Printer,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize win page layout."""
        self.screen: Surface = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.game_state: GameState = game_state
        self.p: Printer = p
        self.width, self.height = resolution
        self._hint_font: font.Font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Update screen, fonts, and layout metrics on window resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._hint_font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )

    def print_win_page(self, player_name: str = "") -> None:
        """Render non-overlapping Victory card and name input box."""
        self.screen.fill(Rgb.BLACK)
        self.p.print_title("YOU WIN!", Rgb.GREEN, None, y_ratio=0.08)

        card_w = max(420, min(680, int(self.width * 0.48)))
        card_h = max(300, min(420, int(self.height * 0.46)))
        card_rect = pygame.Rect(
            (self.width - card_w) // 2,
            int(self.height * 0.26),
            card_w,
            card_h,
        )
        pygame.draw.rect(
            self.screen, Rgb.PANEL_BG, card_rect, border_radius=16
        )
        pygame.draw.rect(
            self.screen, Rgb.GREEN, card_rect, width=2, border_radius=16
        )

        self.p.print_text(
            f"Final Score: {self.game_state.score:,}",
            (-99, card_rect.y + int(card_h * 0.09)),
            Rgb.GOLD,
            None,
            center_text=True,
        )
        self.p.print_text(
            "Enter your name below to save your score:",
            (-99, card_rect.y + int(card_h * 0.24)),
            Rgb.WHITE,
            None,
            center_text=True,
        )

        box_w = min(card_w - 80, 420)
        box_h = max(46, int(card_h * 0.14))
        box_rect = pygame.Rect(
            card_rect.centerx - box_w // 2,
            card_rect.y + int(card_h * 0.41),
            box_w,
            box_h,
        )
        pygame.draw.rect(self.screen, Rgb.HUD_BG, box_rect, border_radius=10)
        pygame.draw.rect(
            self.screen, Rgb.GOLD, box_rect, width=2, border_radius=10
        )

        cursor = "_" if (pygame.time.get_ticks() // 450) % 2 == 0 else " "
        display_name = f"{player_name}{cursor}"
        name_surf = self.content_font.render(display_name, True, Rgb.GREEN)
        self.screen.blit(
            name_surf,
            (
                box_rect.centerx - name_surf.get_width() // 2,
                box_rect.centery - name_surf.get_height() // 2,
            ),
        )

        count_surf = self.p.render_cached(
            self._hint_font,
            f"{len(player_name)}/10 chars (letters, digits, spaces)",
            Rgb.MUTED,
            None,
        )
        self.screen.blit(
            count_surf,
            (
                card_rect.centerx - count_surf.get_width() // 2,
                box_rect.bottom + 12,
            ),
        )

        hint_surf = self.p.render_cached(
            self._hint_font,
            "ENTER to Save   •   ESC to Skip to Menu",
            Rgb.MUTED,
            None,
        )
        self.screen.blit(
            hint_surf,
            (
                card_rect.centerx - hint_surf.get_width() // 2,
                card_rect.bottom - 36,
            ),
        )
