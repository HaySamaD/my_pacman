"""Handles keyboard and mouse navigation for the game pause menu."""

import pygame
from pygame.event import Event

from ..d1_helpers import PAUSE
from ..d2_classes import GameState
from ..d5_display import Gameplay, PausePage


class PauseEvent:
    """Manages pause menu option selection and state transitions."""

    def __init__(self, pause_obj: PausePage, game_state: GameState) -> None:
        """Initialize pause event handler."""
        self.pause_obj: PausePage = pause_obj
        self.game_state: GameState = game_state
        self.open_settings: bool = False

    def _activate_option(self, idx: int, gameplay_page: Gameplay) -> None:
        """Execute selected pause menu action."""
        if idx == 0:
            self.game_state.status = "PLAY"
        elif idx == 1:
            self.open_settings = True
            self.game_state.status = "SETTINGS"
        elif idx == 2:
            self.game_state.status = "MENU"
            self.pause_obj.pos = 0
            gameplay_page.cheat.reset()
            gameplay_page.start_new_game()

    def run_event(self, event: Event, gameplay_page: Gameplay) -> None:
        """Process keyboard and mouse inputs to resume, settings, or menu."""
        if event.type == pygame.MOUSEMOTION:
            self.pause_obj.handle_mouse_motion(event.pos)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            clicked = self.pause_obj.hit_test(event.pos)
            if clicked != -1:
                self._activate_option(clicked, gameplay_page)
            return
        if event.type != pygame.KEYDOWN:
            return

        n = len(PAUSE)
        if event.key == pygame.K_ESCAPE:
            self.game_state.status = "PLAY"
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.pause_obj.pos = (self.pause_obj.pos + 1) % n
        elif event.key in (pygame.K_UP, pygame.K_w):
            self.pause_obj.pos = (self.pause_obj.pos - 1) % n
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._activate_option(self.pause_obj.pos, gameplay_page)
