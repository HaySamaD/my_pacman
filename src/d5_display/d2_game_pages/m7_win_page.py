"""Renders the victory screen with score saving and Endless Mode option."""

from typing import Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import Rgb
from ...d2_classes import GameState
from .. import Printer


class WinPage:
    """Handles victory card, name entry, and Endless Mode launch button."""

    def __init__(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        game_state: GameState,
        p: Printer,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize win page layout and Endless button geometry."""
        self.screen: Surface = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.game_state: GameState = game_state
        self.p: Printer = p
        self.width, self.height = resolution
        self._hint_font: font.Font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )
        self.endless_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._endless_hovered: bool = False
        self._build_layout()

    def _build_layout(self) -> None:
        """Precompute Endless Mode button rectangle."""
        card_w = max(420, min(680, int(self.width * 0.48)))
        card_h = max(340, min(460, int(self.height * 0.52)))
        card_y = int(self.height * 0.23)
        btn_w = min(card_w - 80, 380)
        btn_h = max(42, int(card_h * 0.13))
        self.endless_rect = pygame.Rect(
            (self.width - btn_w) // 2,
            card_y + card_h - btn_h - 46,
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
        """Update screen, fonts, and layout metrics on window resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._hint_font = pygame.font.Font(
            None, max(20, int(self.height * 0.025))
        )
        self._build_layout()

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Update hover highlight on Endless Mode button."""
        self._endless_hovered = self.endless_rect.collidepoint(pos)

    def is_endless_clicked(self, pos: Tuple[int, int]) -> bool:
        """Return True if Endless Mode button was clicked."""
        return self.endless_rect.collidepoint(pos)

    def print_win_page(self, player_name: str = "") -> None:
        """Render Victory card, name input box, and Endless Mode button."""
        self.screen.fill(Rgb.BLACK)
        self.p.print_title("YOU WIN!", Rgb.GREEN, None, y_ratio=0.06)

        card_w = max(420, min(680, int(self.width * 0.48)))
        card_h = max(340, min(460, int(self.height * 0.52)))
        card_rect = pygame.Rect(
            (self.width - card_w) // 2,
            int(self.height * 0.23),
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
            f"Level 10 Cleared! Score: {self.game_state.score:,}",
            (-99, card_rect.y + int(card_h * 0.07)),
            Rgb.GOLD,
            None,
            center_text=True,
        )
        self.p.print_text(
            "Enter name to save score, or enter Endless Mode:",
            (-99, card_rect.y + int(card_h * 0.19)),
            Rgb.WHITE,
            None,
            center_text=True,
        )

        box_w = min(card_w - 80, 420)
        box_h = max(44, int(card_h * 0.13))
        box_rect = pygame.Rect(
            card_rect.centerx - box_w // 2,
            card_rect.y + int(card_h * 0.32),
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
            f"{len(player_name)}/10 chars (ENTER to Save & Exit)",
            Rgb.MUTED,
            None,
        )
        self.screen.blit(
            count_surf,
            (
                card_rect.centerx - count_surf.get_width() // 2,
                box_rect.bottom + 8,
            ),
        )

        pygame.draw.rect(
            self.screen,
            Rgb.PANEL_ALT if self._endless_hovered else Rgb.HUD_BG,
            self.endless_rect,
            border_radius=10,
        )
        pygame.draw.rect(
            self.screen,
            Rgb.CYAN,
            self.endless_rect,
            width=3 if self._endless_hovered else 2,
            border_radius=10,
        )
        esurf = self.p.render_cached(
            self.content_font,
            "Enter Endless Mode [TAB]",
            Rgb.CYAN,
            None,
        )
        self.screen.blit(
            esurf,
            (
                self.endless_rect.centerx - esurf.get_width() // 2,
                self.endless_rect.centery - esurf.get_height() // 2,
            ),
        )

        hint_surf = self.p.render_cached(
            self._hint_font,
            "ENTER Save  •  TAB Endless Mode  •  ESC Menu",
            Rgb.MUTED,
            None,
        )
        self.screen.blit(
            hint_surf,
            (
                card_rect.centerx - hint_surf.get_width() // 2,
                card_rect.bottom - 30,
            ),
        )
