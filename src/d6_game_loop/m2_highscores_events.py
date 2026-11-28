"""Handles keyboard and mouse navigation for the highscores screen."""

import pygame
from pygame.event import Event

from ..d2_classes import GameState
from ..d5_display import HighscoresPage


class HighScoresEvent:
    """Manages navigation inputs on the highscores screen."""

    def __init__(
        self, game_status: GameState, h_score_obj: HighscoresPage
    ) -> None:
        """Initialize highscores event handler."""
        self.game_status: GameState = game_status
        self.h_score_obj: HighscoresPage = h_score_obj

    def run_events(self, event: Event) -> None:
        """Process keyboard and mouse events to return to main menu."""
        if event.type == pygame.MOUSEMOTION:
            self.h_score_obj.handle_mouse_motion(event.pos)
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.h_score_obj.is_back_clicked(event.pos):
                self.game_status.status = "MENU"
            return
        if event.type != pygame.KEYDOWN:
            return

        if event.key in (
            pygame.K_RETURN,
            pygame.K_ESCAPE,
            pygame.K_BACKSPACE,
            pygame.K_SPACE,
        ):
            self.game_status.status = "MENU"
