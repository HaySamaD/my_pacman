"""Handles keyboard and mouse event management for the main menu screen."""

from typing import Optional

import pygame
from pygame.event import Event

from ..d2_classes.m1_dataclasses import GameState
from ..d5_display import Gameplay, MainPage


class MenuEvent:
    """Manages menu option selection and state transitions."""

    def __init__(
        self,
        main_obj: MainPage,
        game_state: GameState,
    ) -> None:
        """Initialize menu event handler with main page and game state."""
        self.main_obj: MainPage = main_obj
        self.game_state: GameState = game_state

    def _activate_option(
        self,
        idx: int,
        running: bool,
        gameplay_page: Optional[Gameplay] = None,
    ) -> bool:
        """Execute action for the selected menu index."""
        if idx == 0:
            if gameplay_page is not None:
                gameplay_page.cheat.reset()
                gameplay_page.start_new_game()
            self.game_state.status = "PLAY"
        elif idx == 1:
            self.game_state.status = "HIGHSCORES"
        elif idx == 2:
            self.game_state.status = "INSTRUCTIONS"
        elif idx == 3:
            running = False
        return running

    def run_event(
        self,
        event: Event,
        running: bool,
        gameplay_page: Optional[Gameplay] = None,
    ) -> bool:
        """Process keyboard or mouse events on the main menu."""
        if event.type == pygame.MOUSEMOTION:
            self.main_obj.handle_mouse_motion(event.pos)
            return running
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            clicked = self.main_obj.hit_test(event.pos)
            if clicked != -1:
                return self._activate_option(clicked, running, gameplay_page)
            return running
        if event.type != pygame.KEYDOWN:
            return running

        if event.key in (pygame.K_DOWN, pygame.K_s):
            self.main_obj.pos = (self.main_obj.pos + 1) % 4
        elif event.key in (pygame.K_UP, pygame.K_w):
            self.main_obj.pos = (self.main_obj.pos - 1) % 4
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            running = self._activate_option(
                self.main_obj.pos, running, gameplay_page
            )
        return running
