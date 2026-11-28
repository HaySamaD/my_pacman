"""Renders a crisp, 3-page interactive Pygame Instructions guide."""

from typing import Dict, List, Optional, Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import INSTRUCTION_PAGES, Rgb
from .. import Printer


class InstructionsPage:
    """Handles 3-page cached instructions cards, page pills, and nav."""

    ACTION_NONE: str = "NONE"
    ACTION_BACK: str = "BACK"
    ACTION_PREV: str = "PREV"
    ACTION_NEXT: str = "NEXT"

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
        """Initialize multi-page instructions layout and cache."""
        del image
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.width, self.height = resolution
        self.page_index: int = 0
        self.total_pages: int = len(INSTRUCTION_PAGES)
        self.pos: int = 1
        self._hovered_btn: Optional[str] = None
        self._hovered_pill: int = -1
        self.back_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.prev_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.next_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.pill_rects: List[pygame.Rect] = []
        self._cached_pages: Dict[int, Surface] = {}
        self._build_geometry()

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Invalidate cached page surfaces and recompute layout on resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._cached_pages.clear()
        self._build_geometry()

    def set_page(self, idx: int) -> None:
        """Switch to a specific instructions page (wrapped)."""
        self.page_index = idx % self.total_pages

    def next_page(self) -> None:
        """Advance to the next instructions page."""
        self.page_index = (self.page_index + 1) % self.total_pages

    def prev_page(self) -> None:
        """Go back to the previous instructions page."""
        self.page_index = (self.page_index - 1) % self.total_pages

    def _build_geometry(self) -> None:
        """Precompute responsive footer buttons and page indicator pills."""
        w, h = self.width, self.height
        footer_h = max(70, int(h * 0.11))
        fy = h - footer_h
        btn_h = max(38, min(52, int(h * 0.052)))
        cy = fy + (footer_h - btn_h) // 2

        nav_w = max(110, min(155, int(w * 0.12)))
        back_w = max(190, min(280, int(w * 0.20)))
        gap = max(14, int(w * 0.02))
        total_w = nav_w * 2 + back_w + gap * 2
        sx = (w - total_w) // 2

        self.prev_rect = pygame.Rect(sx, cy, nav_w, btn_h)
        self.back_rect = pygame.Rect(sx + nav_w + gap, cy, back_w, btn_h)
        self.next_rect = pygame.Rect(
            sx + nav_w + gap + back_w + gap, cy, nav_w, btn_h
        )

        pill_w = max(34, min(46, int(w * 0.032)))
        pill_h = max(22, min(28, int(h * 0.03)))
        pill_gap = 10
        p_total = self.total_pages * pill_w + (self.total_pages - 1) * pill_gap
        px0 = (w - p_total) // 2
        py0 = fy - pill_h - 6
        self.pill_rects = [
            pygame.Rect(
                px0 + i * (pill_w + pill_gap), py0, pill_w, pill_h
            )
            for i in range(self.total_pages)
        ]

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
        if "MOVEMENT" in title or "SURVIVAL" in title:
            pygame.draw.circle(surf, Rgb.YELLOW, (cx, cy), r)
            pygame.draw.polygon(
                surf,
                Rgb.PANEL_BG,
                [(cx, cy), (cx + r, cy - r // 2), (cx + r, cy + r // 2)],
            )
        elif "POWER" in title or "POINT" in title or "DASH" in title:
            pygame.draw.circle(
                surf, Rgb.GOLD, (cx - r // 2, cy), max(3, r // 3)
            )
            pygame.draw.circle(
                surf, Rgb.PINK, (cx + r // 2, cy), max(5, int(r * 0.55))
            )
        elif "DISPLAY" in title or "MISSION" in title or "KEYS" in title:
            rect = pygame.Rect(cx - r, cy - int(r * 0.7), r * 2, int(r * 1.4))
            pygame.draw.rect(surf, Rgb.GREEN, rect, width=2, border_radius=3)
        else:
            pygame.draw.polygon(
                surf,
                Rgb.PINK,
                [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)],
            )

    def _build_page_surface(self, page_idx: int) -> Surface:
        """Render and cache the static 2x2 grid for one instructions page."""
        w, h = self.width, self.height
        surf = pygame.Surface((w, h))
        if pygame.display.get_surface() is not None:
            surf = surf.convert()
        surf.fill(Rgb.BLACK)

        subtitle, sections = INSTRUCTION_PAGES[page_idx]
        t_surf = self.title_font.render("HOW TO PLAY", True, Rgb.YELLOW)
        tx = (w - t_surf.get_width()) // 2
        ty = int(h * 0.035)
        surf.blit(t_surf, (tx, ty))

        sub_font = pygame.font.Font(None, max(18, int(h * 0.024)))
        sub_txt = (
            f"Page {page_idx + 1}/{self.total_pages}  •  {subtitle}"
        )
        sub = sub_font.render(sub_txt, True, Rgb.CYAN)
        sub_y = ty + t_surf.get_height() + max(4, int(h * 0.006))
        surf.blit(sub, ((w - sub.get_width()) // 2, sub_y))

        margin_x = max(24, int(w * 0.05))
        gap_x = max(16, int(w * 0.02))
        gap_y = max(12, int(h * 0.018))
        grid_top = sub_y + sub.get_height() + max(12, int(h * 0.018))
        grid_bottom = (
            self.pill_rects[0].y - 10
            if self.pill_rects
            else self.back_rect.y - 16
        )
        grid_h = max(220, grid_bottom - grid_top)
        card_w = (w - 2 * margin_x - gap_x) // 2
        card_h = (grid_h - gap_y) // 2

        hdr_font = pygame.font.Font(None, max(20, min(32, int(card_h * 0.13))))
        pill_font = pygame.font.Font(
            None, max(16, min(24, int(min(card_w * 0.033, card_h * 0.095))))
        )
        desc_font = pygame.font.Font(
            None, max(17, min(26, int(min(card_w * 0.036, card_h * 0.10))))
        )

        for idx, (sec_title, col_key, rows) in enumerate(sections):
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

            hdr_h = max(34, int(card_h * 0.18))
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

            body_top = cy + hdr_h + max(8, int(card_h * 0.04))
            body_h = card_h - hdr_h - max(14, int(card_h * 0.08))
            row_step = max(24, body_h // max(1, len(rows)))
            pill_w = max(92, min(176, int(card_w * 0.33)))
            pill_h = max(22, min(32, row_step - 6))
            desc_x = cx + 20 + pill_w + 12
            desc_max_w = max(80, cx + card_w - 14 - desc_x)

            for r_idx, (key_lbl, desc) in enumerate(rows):
                ry = body_top + r_idx * row_step
                pill_rect = pygame.Rect(cx + 16, ry, pill_w, pill_h)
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

        self._cached_pages[page_idx] = surf
        return surf

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Update hover highlights for Back, Prev/Next, and page pills."""
        self._hovered_btn = None
        self._hovered_pill = -1
        if self.back_rect.collidepoint(pos):
            self._hovered_btn = self.ACTION_BACK
        elif self.prev_rect.collidepoint(pos):
            self._hovered_btn = self.ACTION_PREV
        elif self.next_rect.collidepoint(pos):
            self._hovered_btn = self.ACTION_NEXT
        else:
            for idx, rect in enumerate(self.pill_rects):
                if rect.collidepoint(pos):
                    self._hovered_pill = idx
                    break

    def handle_mouse_click(self, pos: Tuple[int, int]) -> str:
        """Handle mouse click on Back, Prev/Next, or page indicator pills."""
        if self.back_rect.collidepoint(pos):
            return self.ACTION_BACK
        if self.prev_rect.collidepoint(pos):
            self.prev_page()
            return self.ACTION_PREV
        if self.next_rect.collidepoint(pos):
            self.next_page()
            return self.ACTION_NEXT
        for idx, rect in enumerate(self.pill_rects):
            if rect.collidepoint(pos):
                self.set_page(idx)
                return self.ACTION_NONE
        return self.ACTION_NONE

    def is_back_clicked(self, pos: Tuple[int, int]) -> bool:
        """Return True if Back button was clicked."""
        return self.back_rect.collidepoint(pos)

    def _draw_nav_button(
        self,
        rect: pygame.Rect,
        label: str,
        active: bool,
        col: Tuple[int, int, int],
    ) -> None:
        """Draw a styled footer navigation button."""
        pygame.draw.rect(
            self.screen,
            Rgb.PANEL_ALT if active else Rgb.PANEL_BG,
            rect,
            border_radius=10,
        )
        pygame.draw.rect(
            self.screen,
            col if active else Rgb.BORDER_BLUE,
            rect,
            width=2,
            border_radius=10,
        )
        b_surf = self.p.render_cached(
            self.content_font,
            label,
            col if active else Rgb.WHITE,
            None,
        )
        self.screen.blit(
            b_surf,
            (
                rect.centerx - b_surf.get_width() // 2,
                rect.centery - b_surf.get_height() // 2,
            ),
        )

    def print_instruction_page(self) -> None:
        """Blit cached instructions page, page pills, and footer buttons."""
        page_surf = self._cached_pages.get(self.page_index)
        if page_surf is None:
            page_surf = self._build_page_surface(self.page_index)
        self.screen.blit(page_surf, (0, 0))

        pill_font = pygame.font.Font(None, max(18, int(self.height * 0.022)))
        for idx, rect in enumerate(self.pill_rects):
            is_cur = idx == self.page_index
            is_hov = idx == self._hovered_pill
            bg = (
                Rgb.CYAN
                if is_cur
                else (Rgb.PANEL_ALT if is_hov else Rgb.PANEL_BG)
            )
            fg = Rgb.BLACK if is_cur else Rgb.WHITE
            pygame.draw.rect(self.screen, bg, rect, border_radius=6)
            pygame.draw.rect(
                self.screen,
                Rgb.CYAN if (is_cur or is_hov) else Rgb.BORDER_BLUE,
                rect,
                width=1,
                border_radius=6,
            )
            ps = self.p.render_cached(pill_font, str(idx + 1), fg)
            self.screen.blit(
                ps,
                (
                    rect.centerx - ps.get_width() // 2,
                    rect.centery - ps.get_height() // 2,
                ),
            )

        self._draw_nav_button(
            self.prev_rect,
            "< Prev",
            self._hovered_btn == self.ACTION_PREV,
            Rgb.CYAN,
        )
        self._draw_nav_button(
            self.back_rect,
            "Back [ESC]",
            self._hovered_btn == self.ACTION_BACK,
            Rgb.GREEN,
        )
        self._draw_nav_button(
            self.next_rect,
            "Next >",
            self._hovered_btn == self.ACTION_NEXT,
            Rgb.CYAN,
        )
