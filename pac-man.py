"""Main entry point script for the Pac-Man application."""

from pathlib import Path
import sys
from typing import Optional, Tuple

import pygame

from src.d1_helpers import (
    Color,
    SoundEngine,
    resolve_config_path,
    resolve_highscore_path,
)
from src.d2_classes import GameState
from src.d3_parsing_config_file import Parser, SettingsManager
from src.d4_parsing_highscores import HigherScore
from src.d6_game_loop import GameLoop


def pick_window_resolution() -> Tuple[int, int]:
    """Adapt initial window size (~86-88% of screen) with clean 16:9 ratio."""
    dw, dh = 0, 0
    try:
        pygame.display.init()
        try:
            sizes = pygame.display.get_desktop_sizes()
            if sizes and sizes[0][0] > 0 and sizes[0][1] > 0:
                dw, dh = int(sizes[0][0]), int(sizes[0][1])
        except (pygame.error, AttributeError):
            pass
        if dw <= 0 or dh <= 0:
            info = pygame.display.Info()
            if info.current_w > 0 and info.current_h > 0:
                dw, dh = int(info.current_w), int(info.current_h)
    except pygame.error:
        pass

    if dw <= 0 or dh <= 0:
        return (1280, 720)

    max_w = max(800, min(1920, int(dw * 0.88)))
    max_h = max(600, min(1080, int(dh * 0.86)))
    w = min(max_w, int(max_h * 16 / 9))
    h = min(max_h, int(w * 9 / 16))
    w = max(800, w - (w % 2))
    h = max(600, h - (h % 2))
    return (w, h)


def main() -> None:
    """Resolve config/highscore paths, initialize subsystems, and launch."""
    cli_arg: Optional[str] = None
    if len(sys.argv) == 2:
        cli_arg = sys.argv[1]
        if not cli_arg.endswith(".json"):
            raise Exception(
                f"{Color.RED}❌ JSON format: '{cli_arg}' must be "
                f"a json file{Color.WHITE}\n"
            )
    elif len(sys.argv) > 2:
        raise Exception(
            f"\n{Color.RED}❌ Usage: python3 pac-man.py "
            f"[<config_file>.json]\n{Color.WHITE}\n"
        )

    config_path: Optional[Path] = resolve_config_path(cli_arg)
    if cli_arg is not None and (
        config_path is None or not config_path.exists()
    ):
        config = Parser(cli_arg).conf_obj
    elif config_path is not None:
        config = Parser(str(config_path)).conf_obj
    else:
        config = Parser(None).conf_obj

    hs_path = resolve_highscore_path(config.highscore_filename, config_path)
    highscores_obj = HigherScore(hs_path)
    game_state_obj = GameState()
    nbr_levels: int = len(config.levels_data)
    resolution = pick_window_resolution()

    settings = SettingsManager()
    sound = SoundEngine(
        enabled=settings.sfx_enabled, volume=settings.sfx_volume
    )
    game = GameLoop(
        config,
        highscores_obj,
        game_state_obj,
        nbr_levels,
        resolution,
        settings=settings,
        sound=sound,
    )
    game.game_loop()


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt, ImportError) as e:
        print(e)
