"""Handles keyboard and mouse navigation for the 3-page instructions."""

import pygame
from pygame.event import Event

from ..d2_classes import GameState
from ..d5_display import InstructionsPage


class InstructionsEvents:
    """Manages page switching and exit inputs on the instructions screen."""

    def __init__(
        self, instruction_obj: InstructionsPage, game_state: GameState
    ) -> None:
        """Initialize instructions event handler."""
        self.instruction_obj: InstructionsPage = instruction_obj
        self.game_state: GameState = game_state

    def run_events(self, event: Event) -> None:
        """Process keyboard and mouse events for paging or returning."""
        if event.type == pygame.MOUSEMOTION:
            self.instruction_obj.handle_mouse_motion(event.pos)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            action = self.instruction_obj.handle_mouse_click(event.pos)
            if action == InstructionsPage.ACTION_BACK:
                self.game_state.status = "MENU"
            return
        if event.type != pygame.KEYDOWN:
            return

        if event.key in (
            pygame.K_RIGHT,
            pygame.K_d,
            pygame.K_PAGEDOWN,
        ):
            self.instruction_obj.next_page()
        elif event.key in (
            pygame.K_LEFT,
            pygame.K_a,
            pygame.K_PAGEUP,
        ):
            self.instruction_obj.prev_page()
        elif event.key in (
            pygame.K_RETURN,
            pygame.K_ESCAPE,
            pygame.K_BACKSPACE,
            pygame.K_SPACE,
        ):
            self.game_state.status = "MENU"
