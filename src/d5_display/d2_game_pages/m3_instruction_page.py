"""Renders a crisp, native, responsive Pygame Instructions screen."""

from typing import Dict, List, Optional, Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import INSTRUCTION_SECTIONS, Rgb
from .. import Printer


class InstructionsPage:
    """Handles natively rendered instructions cards and Back button."""

    SECTION_COLORS: Dict[str, Tuple[int, int, int]] = {
        "CYAN": Rgb.CYAN,
        "GOLD": Rgb.GOLD,
        "GREEN": Rgb.GREEN,
        "PINK": Rgb.PINK,
    }

    def __init__(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        p: Printer,
        image: Optional[Surface] = None,
        resolution: Tuple[int, int] = (1920, 1080),
    ) -> None:
        """Initialize instructions layout and pre-render cached surface."""
        del image
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.width, self.height = resolution
        self.pos: int = 1
        self._hovered: bool = False
        self.back_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._cached_page: Optional[Surface] = None
        self._build_layout()

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Rebuild cached instructions surface for the new screen size."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._build_layout()

    def _wrap_text(
        self, text: str, fnt: font.Font, max_w: int
    ) -> List[str]:
        """Wrap text cleanly so no line exceeds max_w pixels."""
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

    def _draw_card_icon(
        self, surf: Surface, title: str, cx: int, cy: int, r: int
    ) -> None:
        """Draw a crisp native vector badge next to each card header."""
        if title == "MOVEMENT":
            pygame.draw.circle(surf, Rgb.YELLOW, (cx, cy), r)
            pygame.draw.polygon(
                surf,
                Rgb.PANEL_BG,
                [(cx, cy), (cx + r, cy - r // 2), (cx + r, cy + r // 2)],
            )
        elif title == "OBJECTIVES & POWER":
            pygame.draw.circle(
                surf, Rgb.GOLD, (cx - r // 2, cy), max(3, r // 3)
            )
            pygame.draw.circle(
                surf, Rgb.PINK, (cx + r // 2, cy), max(5, int(r * 0.55))
            )
        elif title == "DISPLAY & NAVIGATION":
            rect = pygame.Rect(cx - r, cy - int(r * 0.7), r * 2, int(r * 1.4))
            pygame.draw.rect(surf, Rgb.GREEN, rect, width=2, border_radius=3)
        else:
            pygame.draw.polygon(
                surf,
                Rgb.PINK,
                [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)],
            )

    def _build_layout(self) -> None:
        """Render and cache the static 2x2 instructions grid and header."""
        w, h = self.width, self.height
        footer_h = max(68, int(h * 0.10))
        btn_w = max(230, min(360, int(w * 0.24)))
        btn_h = max(42, min(58, int(h * 0.055)))
        self.back_rect = pygame.Rect(
            (w - btn_w) // 2,
            h - footer_h + (footer_h - btn_h) // 2,
            btn_w,
            btn_h,
        )

        surf = pygame.Surface((w, h))
        if pygame.display.get_surface() is not None:
            surf = surf.convert()
        surf.fill(Rgb.BLACK)

        # Title + subtitle
        t_surf = self.title_font.render("HOW TO PLAY", True, Rgb.YELLOW)
        tx = (w - t_surf.get_width()) // 2
        ty = int(h * 0.04)
        surf.blit(t_surf, (tx, ty))

        sub_font = pygame.font.Font(None, max(18, int(h * 0.024)))
        sub = sub_font.render(
            "Controls, Power Pellets, Fullscreen & In-Game Cheat Panel",
            True,
            Rgb.MUTED,
        )
        sub_y = ty + t_surf.get_height() + max(4, int(h * 0.006))
        surf.blit(sub, ((w - sub.get_width()) // 2, sub_y))

        # 2x2 Grid geometry
        margin_x = max(24, int(w * 0.05))
        gap_x = max(16, int(w * 0.02))
        gap_y = max(14, int(h * 0.02))
        grid_top = sub_y + sub.get_height() + max(14, int(h * 0.022))
        grid_bottom = self.back_rect.y - max(14, int(h * 0.02))
        grid_h = max(240, grid_bottom - grid_top)
        card_w = (w - 2 * margin_x - gap_x) // 2
        card_h = (grid_h - gap_y) // 2

        hdr_font = pygame.font.Font(None, max(22, min(36, int(card_h * 0.13))))
        pill_font = pygame.font.Font(
            None, max(17, min(26, int(min(card_w * 0.036, card_h * 0.095))))
        )
        desc_font = pygame.font.Font(
            None, max(18, min(28, int(min(card_w * 0.038, card_h * 0.10))))
        )

        for idx, (sec_title, col_key, rows) in enumerate(INSTRUCTION_SECTIONS):
            col_idx = idx % 2
            row_idx = idx // 2
            cx = margin_x + col_idx * (card_w + gap_x)
            cy = grid_top + row_idx * (card_h + gap_y)
            card_rect = pygame.Rect(cx, cy, card_w, card_h)
            accent = self.SECTION_COLORS.get(col_key, Rgb.CYAN)

            pygame.draw.rect(surf, Rgb.PANEL_BG, card_rect, border_radius=14)
            pygame.draw.rect(
                surf, Rgb.BORDER_BLUE, card_rect, width=2, border_radius=14
            )

            # Card header bar
            hdr_h = max(36, int(card_h * 0.18))
            pygame.draw.line(
                surf,
                Rgb.BORDER_BLUE,
                (cx + 16, cy + hdr_h),
                (cx + card_w - 16, cy + hdr_h),
                width=1,
            )
            icon_r = max(7, min(11, hdr_h // 4))
            self._draw_card_icon(
                surf, sec_title, cx + 26, cy + hdr_h // 2, icon_r
            )
            h_surf = hdr_font.render(sec_title, True, accent)
            surf.blit(
                h_surf,
                (
                    cx + 26 + icon_r * 2,
                    cy + (hdr_h - h_surf.get_height()) // 2,
                ),
            )

            # Rows inside card
            body_top = cy + hdr_h + max(10, int(card_h * 0.04))
            body_h = card_h - hdr_h - max(16, int(card_h * 0.08))
            row_step = max(28, body_h // max(1, len(rows)))
            pill_w = max(96, min(185, int(card_w * 0.33)))
            pill_h = max(24, min(34, row_step - 8))
            desc_x = cx + 22 + pill_w + 14
            desc_max_w = max(80, cx + card_w - 16 - desc_x)

            for r_idx, (key_lbl, desc) in enumerate(rows):
                ry = body_top + r_idx * row_step
                pill_rect = pygame.Rect(cx + 18, ry, pill_w, pill_h)
                pygame.draw.rect(
                    surf, Rgb.PANEL_ALT, pill_rect, border_radius=7
                )
                pygame.draw.rect(
                    surf, accent, pill_rect, width=1, border_radius=7
                )
                k_surf = pill_font.render(key_lbl, True, accent)
                surf.blit(
                    k_surf,
                    (
                        pill_rect.centerx - k_surf.get_width() // 2,
                        pill_rect.centery - k_surf.get_height() // 2,
                    ),
                )

                wrapped = self._wrap_text(desc, desc_font, desc_max_w)
                line_h = desc_font.get_linesize()
                total_text_h = len(wrapped) * line_h
                text_y = pill_rect.centery - total_text_h // 2
                for line in wrapped[:2]:
                    d_surf = desc_font.render(line, True, Rgb.WHITE)
                    surf.blit(d_surf, (desc_x, text_y))
                    text_y += line_h

        self._cached_page = surf

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Update hover highlight for Back button."""
        self._hovered = self.back_rect.collidepoint(pos)

    def is_back_clicked(self, pos: Tuple[int, int]) -> bool:
        """Return True if Back button was clicked."""
        return self.back_rect.collidepoint(pos)

    def print_instruction_page(self) -> None:
        """Blit cached instructions page and interactive Back button."""
        if self._cached_page is not None:
            self.screen.blit(self._cached_page, (0, 0))
        else:
            self.screen.fill(Rgb.BLACK)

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
