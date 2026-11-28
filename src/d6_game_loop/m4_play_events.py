"""Manages top-level gameplay screen events such as pausing."""

import pygame
from pygame.event import Event

from ..d2_classes import GameState


class PlayEvent:
    """Handles global play-mode navigation events without mutating timers."""

    def __init__(self, game_state: GameState, nbr_levels: int) -> None:
        """Initialize play event handler."""
        self.game_state: GameState = game_state
        self.nbr_levels: int = nbr_levels

    def run_event(
        self, event: Event, pause_key: int = pygame.K_ESCAPE
    ) -> bool:
        """Check pause trigger; return True if transition occurred."""
        if event.type == pygame.KEYDOWN and event.key in (
            pause_key,
            pygame.K_ESCAPE,
        ):
            self.game_state.status = "PAUSE"
            return True
        return False
