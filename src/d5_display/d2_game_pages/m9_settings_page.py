"""Interactive 3-tab Settings screen (Controls, Video, Audio & FX)."""

from typing import List, Optional, Tuple

import pygame
from pygame import font
from pygame.surface import Surface

from ...d1_helpers import Rgb
from ...d3_parsing_config_file import (
    ACTION_LABELS,
    DISPLAY_MODE_OPTIONS,
    FPS_OPTIONS,
    QUALITY_OPTIONS,
    RESOLUTION_PRESETS,
    SettingsManager,
)
from ..d1_helpers import Printer


class SettingsPage:
    """Renders 3-tab Settings UI with full keyboard and mouse support."""

    TABS: Tuple[str, ...] = ("Controls", "Video", "Audio & FX")
    ACTION_NONE: str = "NONE"
    ACTION_BACK: str = "BACK"
    ACTION_APPLY_VIDEO: str = "APPLY_VIDEO"
    ACTION_APPLY_AUDIO: str = "APPLY_AUDIO"

    def __init__(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        p: Printer,
        settings: SettingsManager,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize settings page layout, tabs, and fonts."""
        self.screen = screen
        self.title_font: font.Font = title_font
        self.content_font: font.Font = content_font
        self.p: Printer = p
        self.settings: SettingsManager = settings
        self.width, self.height = resolution
        self.tab_index: int = 0
        self.row_index: int = 0
        self.awaiting_bind_action: Optional[str] = None
        self.status_msg: str = ""
        self.status_color: Tuple[int, int, int] = Rgb.CYAN

        self.tab_rects: List[pygame.Rect] = []
        self.row_rects: List[pygame.Rect] = []
        self.reset_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self.back_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._card_rect: pygame.Rect = pygame.Rect(0, 0, 0, 0)
        self._hovered_btn: Optional[str] = None
        self._row_font: font.Font = pygame.font.Font(None, 24)
        self._sub_font: font.Font = pygame.font.Font(None, 20)
        self._build_layout()

    def on_resize(
        self,
        screen: Surface,
        title_font: font.Font,
        content_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Recompute geometry and fonts on window resize."""
        self.screen = screen
        self.title_font = title_font
        self.content_font = content_font
        self.width, self.height = resolution
        self._build_layout()

    def _current_row_count(self) -> int:
        """Return number of interactive rows on the active tab."""
        if self.tab_index == 0:
            return len(ACTION_LABELS)
        if self.tab_index == 1:
            return 4
        return 3

    def _build_layout(self) -> None:
        """Compute responsive tab, card, row, and footer button rects."""
        w, h = self.width, self.height
        self._row_font = pygame.font.Font(
            None, max(18, min(28, int(min(w * 0.020, h * 0.032))))
        )
        self._sub_font = pygame.font.Font(
            None, max(16, min(23, int(h * 0.024)))
        )

        card_w = max(460, min(860, int(w * 0.72)))
        card_x = (w - card_w) // 2
        tab_y = int(h * 0.16)
        tab_h = max(36, min(48, int(h * 0.055)))
        tab_gap = 10
        tab_w = (card_w - tab_gap * 2) // 3
        self.tab_rects = [
            pygame.Rect(card_x + i * (tab_w + tab_gap), tab_y, tab_w, tab_h)
            for i in range(3)
        ]

        footer_h = max(68, int(h * 0.11))
        card_y = tab_y + tab_h + 12
        card_h = max(220, h - card_y - footer_h - 14)
        self._card_rect = pygame.Rect(card_x, card_y, card_w, card_h)

        btn_h = max(38, min(50, int(h * 0.052)))
        btn_y = h - footer_h + (footer_h - btn_h) // 2
        reset_w = max(190, min(270, int(w * 0.22)))
        back_w = max(170, min(240, int(w * 0.18)))
        gap = max(16, int(w * 0.025))
        sx = (w - (reset_w + back_w + gap)) // 2
        self.reset_rect = pygame.Rect(sx, btn_y, reset_w, btn_h)
        self.back_rect = pygame.Rect(sx + reset_w + gap, btn_y, back_w, btn_h)
        self._rebuild_row_rects()

    def _rebuild_row_rects(self) -> None:
        """Compute row rectangles for the active tab."""
        n = self._current_row_count()
        card = self._card_rect
        pad_x = max(18, int(card.width * 0.04))
        top_y = card.y + 18
        avail_h = max(140, card.height - 46)
        step = max(28, min(52, avail_h // max(1, n)))
        self.row_rects = [
            pygame.Rect(
                card.x + pad_x,
                top_y + i * step,
                card.width - pad_x * 2,
                step - 6,
            )
            for i in range(n)
        ]

    def switch_tab(self, idx: int) -> None:
        """Change active settings tab and reset row selection."""
        self.tab_index = idx % len(self.TABS)
        self.row_index = 0
        self.awaiting_bind_action = None
        self.status_msg = ""
        self._rebuild_row_rects()

    def move_row(self, delta: int) -> None:
        """Move selected row cursor up or down."""
        n = self._current_row_count()
        self.row_index = (self.row_index + delta) % n

    def _activate_row(self, idx: int, step: int = 1) -> str:
        """Mutate or start binding for row idx on the active tab."""
        self.row_index = idx
        if self.tab_index == 0:
            action_id = ACTION_LABELS[idx][0]
            self.awaiting_bind_action = action_id
            self.status_msg = "Press any key to bind (ESC to cancel)"
            self.status_color = Rgb.YELLOW
            return self.ACTION_NONE

        if self.tab_index == 1:
            if idx == 0:
                self.settings.display_mode = self.settings.cycle_option(
                    self.settings.display_mode, DISPLAY_MODE_OPTIONS, step
                )
            elif idx == 1:
                self.settings.resolution_preset = self.settings.cycle_option(
                    self.settings.resolution_preset, RESOLUTION_PRESETS, step
                )
            elif idx == 2:
                self.settings.fps_limit = self.settings.cycle_option(
                    self.settings.fps_limit, FPS_OPTIONS, step
                )
            elif idx == 3:
                self.settings.quality = self.settings.cycle_option(
                    self.settings.quality, QUALITY_OPTIONS, step
                )
            self.settings.save()
            self.status_msg = "Video settings updated"
            self.status_color = Rgb.SUCCESS
            return self.ACTION_APPLY_VIDEO

        if idx == 0:
            self.settings.sfx_enabled = not self.settings.sfx_enabled
        elif idx == 1:
            new_vol = round(self.settings.sfx_volume + 0.1 * step, 2)
            self.settings.sfx_volume = max(0.0, min(1.0, new_vol))
        elif idx == 2:
            self.settings.screen_fx = not self.settings.screen_fx
        self.settings.save()
        self.status_msg = "Audio & FX settings updated"
        self.status_color = Rgb.SUCCESS
        return self.ACTION_APPLY_AUDIO

    def adjust_selected(self, step: int = 1) -> str:
        """Adjust or activate the currently highlighted row."""
        return self._activate_row(self.row_index, step)

    def reset_current(self) -> str:
        """Reset keys (Controls tab) or all defaults (other tabs)."""
        self.awaiting_bind_action = None
        if self.tab_index == 0:
            self.settings.reset_default_keys()
            self.status_msg = "Default keys restored"
            self.status_color = Rgb.SUCCESS
            return self.ACTION_NONE
        self.settings.reset_all_defaults()
        self.status_msg = "All settings reset to defaults"
        self.status_color = Rgb.SUCCESS
        return self.ACTION_APPLY_VIDEO

    def handle_mouse_motion(self, pos: Tuple[int, int]) -> None:
        """Update hover highlight for tabs, rows, and footer buttons."""
        self._hovered_btn = None
        if self.back_rect.collidepoint(pos):
            self._hovered_btn = self.ACTION_BACK
            return
        if self.reset_rect.collidepoint(pos):
            self._hovered_btn = "RESET"
            return
        for idx, rect in enumerate(self.row_rects):
            if rect.collidepoint(pos):
                self.row_index = idx
                return

    def handle_mouse_click(self, pos: Tuple[int, int]) -> str:
        """Process mouse clicks on tabs, rows, reset, and Back."""
        if self.back_rect.collidepoint(pos):
            self.awaiting_bind_action = None
            return self.ACTION_BACK
        if self.reset_rect.collidepoint(pos):
            return self.reset_current()
        for idx, rect in enumerate(self.tab_rects):
            if rect.collidepoint(pos):
                self.switch_tab(idx)
                return self.ACTION_NONE
        for idx, rect in enumerate(self.row_rects):
            if rect.collidepoint(pos):
                return self._activate_row(idx, 1)
        return self.ACTION_NONE

    def _rows_for_display(self) -> List[Tuple[str, str, Tuple[int, int, int]]]:
        """Build (label, value, color) tuples for active tab."""
        if self.tab_index == 0:
            out: List[Tuple[str, str, Tuple[int, int, int]]] = []
            for act_id, lbl in ACTION_LABELS:
                if self.awaiting_bind_action == act_id:
                    out.append((lbl, "PRESS A KEY...", Rgb.YELLOW))
                else:
                    out.append(
                        (lbl, self.settings.key_name(act_id), Rgb.CYAN)
                    )
            return out
        if self.tab_index == 1:
            fps_val = (
                "Unlimited"
                if self.settings.fps_limit == 0
                else f"{self.settings.fps_limit} FPS"
            )
            q_col = (
                Rgb.ORANGE
                if self.settings.is_low_spec
                else Rgb.SUCCESS
            )
            return [
                ("Display Mode", self.settings.display_mode, Rgb.CYAN),
                ("Resolution", self.settings.resolution_preset, Rgb.GOLD),
                ("FPS Limit", fps_val, Rgb.WHITE),
                ("Graphics Quality", self.settings.quality, q_col),
            ]
        sfx_col = Rgb.SUCCESS if self.settings.sfx_enabled else Rgb.DANGER
        fx_col = Rgb.SUCCESS if self.settings.screen_fx else Rgb.MUTED
        return [
            (
                "Retro Arcade SFX",
                "ON" if self.settings.sfx_enabled else "OFF",
                sfx_col,
            ),
            (
                "SFX Volume",
                f"{int(round(self.settings.sfx_volume * 100))}%",
                Rgb.GOLD,
            ),
            (
                "Screen Flash / FX",
                "ON" if self.settings.screen_fx else "OFF",
                fx_col,
            ),
        ]

    def print_settings_page(self) -> None:
        """Render settings title, tabs, active rows, and footer buttons."""
        self.screen.fill(Rgb.BLACK)
        self.p.print_title("SETTINGS", Rgb.CYAN, None, y_ratio=0.04)

        for idx, title in enumerate(self.TABS):
            rect = self.tab_rects[idx]
            active = idx == self.tab_index
            pygame.draw.rect(
                self.screen,
                Rgb.PANEL_ALT if active else Rgb.PANEL_BG,
                rect,
                border_radius=10,
            )
            pygame.draw.rect(
                self.screen,
                Rgb.CYAN if active else Rgb.BORDER_BLUE,
                rect,
                width=2 if active else 1,
                border_radius=10,
            )
            ts = self.p.render_cached(
                self._row_font,
                title,
                Rgb.CYAN if active else Rgb.MUTED,
            )
            self.screen.blit(
                ts,
                (
                    rect.centerx - ts.get_width() // 2,
                    rect.centery - ts.get_height() // 2,
                ),
            )

        pygame.draw.rect(
            self.screen, Rgb.PANEL_BG, self._card_rect, border_radius=14
        )
        pygame.draw.rect(
            self.screen,
            Rgb.BORDER_BLUE,
            self._card_rect,
            width=2,
            border_radius=14,
        )

        rows = self._rows_for_display()
        for idx, (lbl, val, v_col) in enumerate(rows):
            rect = self.row_rects[idx]
            sel = idx == self.row_index
            pygame.draw.rect(
                self.screen,
                Rgb.PANEL_ALT if sel else Rgb.HUD_BG,
                rect,
                border_radius=8,
            )
            if sel:
                pygame.draw.rect(
                    self.screen, Rgb.YELLOW, rect, width=2, border_radius=8
                )
            ls = self.p.render_cached(
                self._row_font, lbl, Rgb.WHITE if sel else Rgb.SILVER
            )
            vs = self.p.render_cached(self._row_font, val, v_col)
            self.screen.blit(
                ls, (rect.x + 14, rect.centery - ls.get_height() // 2)
            )
            self.screen.blit(
                vs,
                (
                    rect.right - vs.get_width() - 14,
                    rect.centery - vs.get_height() // 2,
                ),
            )

        if self.status_msg:
            ms = self.p.render_cached(
                self._sub_font, self.status_msg, self.status_color
            )
            self.screen.blit(
                ms,
                (
                    self._card_rect.centerx - ms.get_width() // 2,
                    self._card_rect.bottom - ms.get_height() - 8,
                ),
            )

        reset_lbl = (
            "Reset Default Keys"
            if self.tab_index == 0
            else "Reset All Defaults"
        )
        for rect, lbl, hovered, col in (
            (
                self.reset_rect,
                reset_lbl,
                self._hovered_btn == "RESET",
                Rgb.ORANGE,
            ),
            (
                self.back_rect,
                "Back [ESC]",
                self._hovered_btn == self.ACTION_BACK,
                Rgb.GREEN,
            ),
        ):
            pygame.draw.rect(
                self.screen,
                Rgb.PANEL_ALT if hovered else Rgb.PANEL_BG,
                rect,
                border_radius=10,
            )
            pygame.draw.rect(
                self.screen,
                col if hovered else Rgb.BORDER_BLUE,
                rect,
                width=2,
                border_radius=10,
            )
            bs = self.p.render_cached(
                self._row_font, lbl, col if hovered else Rgb.WHITE
            )
            self.screen.blit(
                bs,
                (
                    rect.centerx - bs.get_width() // 2,
                    rect.centery - bs.get_height() // 2,
                ),
            )
