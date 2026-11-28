"""Handles keyboard and mouse events on the Difficulty Selection screen."""

import pygame
from pygame.event import Event

from ..d2_classes import GameState
from ..d5_display import DifficultySelectPage, Gameplay


class DifficultyEvent:
    """Manages tier selection, launching gameplay, and returning to menu."""

    def __init__(
        self,
        difficulty_page: DifficultySelectPage,
        game_state: GameState,
    ) -> None:
        """Initialize difficulty event handler."""
        self.difficulty_page: DifficultySelectPage = difficulty_page
        self.game_state: GameState = game_state

    def _launch_game(self, gameplay_page: Gameplay) -> None:
        """Apply chosen difficulty profile and start Level 1."""
        profile = self.difficulty_page.selected_profile
        gameplay_page.cheat.reset()
        gameplay_page.set_difficulty(profile)
        gameplay_page.start_new_game()
        self.game_state.status = "PLAY"

    def run_event(self, event: Event, gameplay_page: Gameplay) -> None:
        """Process keyboard and mouse inputs on DifficultySelectPage."""
        if event.type == pygame.MOUSEMOTION:
            self.difficulty_page.handle_mouse_motion(event.pos)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            action = self.difficulty_page.handle_mouse_click(event.pos)
            if action == DifficultySelectPage.ACTION_LAUNCH:
                self._launch_game(gameplay_page)
            elif action == DifficultySelectPage.ACTION_BACK:
                self.game_state.status = "MENU"
            return
        if event.type != pygame.KEYDOWN:
            return

        if event.key in (pygame.K_DOWN, pygame.K_s):
            self.difficulty_page.move_selection(1)
        elif event.key in (pygame.K_UP, pygame.K_w):
            self.difficulty_page.move_selection(-1)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._launch_game(gameplay_page)
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.game_state.status = "MENU"
