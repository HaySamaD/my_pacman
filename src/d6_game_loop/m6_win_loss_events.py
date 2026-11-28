"""Manages name input, highscore saving, and Endless Mode entry."""

from typing import Optional

import pygame
from pygame.event import Event

from ..d2_classes import GameState
from ..d4_parsing_highscores import HigherScore
from ..d5_display import Gameplay, WinPage


class WinLossEvent:
    """Handles name entry, highscores, and Endless Mode transition."""

    def __init__(
        self,
        highscores_obj: HigherScore,
        game_status: GameState,
        height: int,
        win_page: Optional[WinPage] = None,
    ) -> None:
        """Initialize win/loss event handler."""
        self.highscores_obj: HigherScore = highscores_obj
        self.game_status: GameState = game_status
        self.height: int = height
        self.win_page: Optional[WinPage] = win_page
        self.player_name: str = ""

    def run_event(
        self,
        event: Event,
        gameplay_page: Optional[Gameplay] = None,
    ) -> str:
        """Capture name input, save on Enter, or launch Endless Mode."""
        if (
            self.game_status.status == "WIN"
            and self.win_page is not None
            and gameplay_page is not None
        ):
            if event.type == pygame.MOUSEMOTION:
                self.win_page.handle_mouse_motion(event.pos)
                return self.player_name
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == 1
                and self.win_page.is_endless_clicked(event.pos)
            ):
                self.player_name = ""
                gameplay_page.enter_endless_mode()
                return self.player_name

        if event.type != pygame.KEYDOWN:
            return self.player_name

        if (
            self.game_status.status == "WIN"
            and event.key == pygame.K_TAB
            and gameplay_page is not None
        ):
            self.player_name = ""
            gameplay_page.enter_endless_mode()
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
