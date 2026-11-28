"""Handles keyboard and mouse navigation for the instructions screen."""

import pygame
from pygame.event import Event

from ..d2_classes import GameState
from ..d5_display import InstructionsPage


class InstructionsEvents:
    """Manages navigation inputs on the instructions screen."""

    def __init__(
        self, instruction_obj: InstructionsPage, game_state: GameState
    ) -> None:
        """Initialize instructions event handler."""
        self.instruction_obj: InstructionsPage = instruction_obj
        self.game_state: GameState = game_state

    def run_events(self, event: Event) -> None:
        """Process keyboard and mouse events to return to main menu."""
        if event.type == pygame.MOUSEMOTION:
            self.instruction_obj.handle_mouse_motion(event.pos)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.instruction_obj.is_back_clicked(event.pos):
                self.game_state.status = "MENU"
            return
        if event.type != pygame.KEYDOWN:
            return

        if event.key in (
            pygame.K_RETURN,
            pygame.K_ESCAPE,
            pygame.K_BACKSPACE,
            pygame.K_SPACE,
        ):
            self.game_state.status = "MENU"
