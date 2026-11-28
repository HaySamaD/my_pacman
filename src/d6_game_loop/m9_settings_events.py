"""Handles keyboard and mouse events for the 3-tab Settings screen."""

from typing import Tuple

import pygame
from pygame.event import Event

from ..d1_helpers import Rgb
from ..d2_classes import GameState
from ..d5_display import SettingsPage


class SettingsEvent:
    """Manages tab switching, key rebinding, and option adjustments."""

    def __init__(
        self, settings_page: SettingsPage, game_state: GameState
    ) -> None:
        """Initialize settings event handler."""
        self.settings_page: SettingsPage = settings_page
        self.game_state: GameState = game_state
        self.return_status: str = "MENU"

    def run_event(self, event: Event) -> Tuple[bool, bool]:
        """Process input; return (apply_video, apply_audio)."""
        if event.type == pygame.MOUSEMOTION:
            self.settings_page.handle_mouse_motion(event.pos)
            return False, False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            act = self.settings_page.handle_mouse_click(event.pos)
            if act == SettingsPage.ACTION_BACK:
                self.game_state.status = self.return_status
            return (
                act == SettingsPage.ACTION_APPLY_VIDEO,
                act == SettingsPage.ACTION_APPLY_AUDIO,
            )
        if event.type != pygame.KEYDOWN:
            return False, False

        if self.settings_page.awaiting_bind_action is not None:
            act_id = self.settings_page.awaiting_bind_action
            if event.key == pygame.K_ESCAPE:
                self.settings_page.awaiting_bind_action = None
                self.settings_page.status_msg = "Rebind cancelled"
                self.settings_page.status_color = Rgb.MUTED
                return False, False
            ok, msg = self.settings_page.settings.set_keybind(
                act_id, event.key
            )
            self.settings_page.status_msg = msg
            self.settings_page.status_color = (
                Rgb.SUCCESS if ok else Rgb.DANGER
            )
            if ok:
                self.settings_page.awaiting_bind_action = None
            return False, False

        if event.key == pygame.K_ESCAPE:
            self.game_state.status = self.return_status
            return False, False
        if event.key == pygame.K_TAB:
            self.settings_page.switch_tab(self.settings_page.tab_index + 1)
            return False, False
        if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
            self.settings_page.switch_tab(event.key - pygame.K_1)
            return False, False
        if event.key in (pygame.K_DOWN, pygame.K_s):
            self.settings_page.move_row(1)
            return False, False
        if event.key in (pygame.K_UP, pygame.K_w):
            self.settings_page.move_row(-1)
            return False, False
        if event.key in (
            pygame.K_RIGHT,
            pygame.K_d,
            pygame.K_RETURN,
            pygame.K_SPACE,
        ):
            act = self.settings_page.adjust_selected(1)
            return (
                act == SettingsPage.ACTION_APPLY_VIDEO,
                act == SettingsPage.ACTION_APPLY_AUDIO,
            )
        if event.key in (pygame.K_LEFT, pygame.K_a):
            act = self.settings_page.adjust_selected(-1)
            return (
                act == SettingsPage.ACTION_APPLY_VIDEO,
                act == SettingsPage.ACTION_APPLY_AUDIO,
            )
        return False, False
