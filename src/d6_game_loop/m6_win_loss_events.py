"""Manages player name input and highscore saving on win or loss screens."""

import pygame
from pygame.event import Event

from ..d2_classes import GameState
from ..d4_parsing_highscores import HigherScore


class WinLossEvent:
    """Handles character entry for player names and updates highscores."""

    def __init__(
        self,
        highscores_obj: HigherScore,
        game_status: GameState,
        height: int,
    ) -> None:
        """Initialize win/loss event handler."""
        self.highscores_obj: HigherScore = highscores_obj
        self.game_status: GameState = game_status
        self.height: int = height
        self.player_name: str = ""

    def run_event(self, event: Event) -> str:
        """Capture printable name characters, save on Enter, or skip on ESC."""
        if event.type != pygame.KEYDOWN:
            return self.player_name

        if event.key == pygame.K_ESCAPE:
            self.player_name = ""
            self.game_status.status = "MENU"
        elif event.key == pygame.K_RETURN:
            cleaned = self.player_name.strip()
            if cleaned:
                self.highscores_obj.add_new_score(
                    {"name": cleaned, "score": self.game_status.score}
                )
                self.highscores_obj.save_top_10_scores()
                self.player_name = ""
                self.game_status.status = "MENU"
        elif event.key == pygame.K_BACKSPACE:
            self.player_name = self.player_name[:-1]
        else:
            char: str = event.unicode
            if (
                char
                and char.isprintable()
                and (char.isalnum() or char == " ")
                and len(self.player_name) < 10
            ):
                self.player_name += char
        return self.player_name
