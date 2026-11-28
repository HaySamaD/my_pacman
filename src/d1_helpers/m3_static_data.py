"""Provides static constants including default config, menus, and help."""

from typing import Dict, List, Tuple

DEFAULT_CONFIG = {
    "highscore_filename": "highscores.json",
    "levels_data": [
        {"width": 20, "height": 20, "pacgum": 42} for _ in range(10)
    ],
    "lives": 3,
    "points_per_pacgum": 10,
    "points_per_super_pacgum": 20,
    "points_per_ghost": 40,
    "seed": 42,
    "level_max_time": 90,
}

MENU: List[str] = ["Start Game", "View Highscores", "Instructions", "Exit"]

INSTRUCTIONS: List[str] = [
    "CONTROLS & GAME INSTRUCTIONS",
    "1. Movement: Arrow Keys or WASD to navigate corridors.",
    "2. Objectives: Collect all Pacgums & 4 corner Super-Pacgums "
    "across 10 levels.",
    "3. Power Pellets: Super-Pacgums make ghosts edible for bonus points.",
    "4. Display & Navigation: F11 toggles Fullscreen; ESC pauses or returns.",
    "   Mouse & keyboard are supported across menus and panels.",
    "5. Cheat Mode (C): I Invincibility | N Skip Level | P +500 Score | "
    "T Refill Timer | S Speed Boost.",
]

INSTRUCTION_SECTIONS: Tuple[
    Tuple[str, str, Tuple[Tuple[str, str], ...]], ...
] = (
    (
        "MOVEMENT",
        "CYAN",
        (
            ("ARROWS / WASD", "Move Pac-Man through corridors"),
            ("BUFFERED TURNS", "Hold or tap next turn before corners"),
            ("NO WALL CLIP", "Corridors block walls; stay aligned"),
        ),
    ),
    (
        "OBJECTIVES & POWER",
        "GOLD",
        (
            ("PACGUMS", "Eat all corridor dots to clear the level"),
            ("SUPER-PACGUMS", "4 corners grant temporary ghost-eating"),
            ("10 LEVELS", "Beat all levels before losing all lives"),
        ),
    ),
    (
        "DISPLAY & NAVIGATION",
        "GREEN",
        (
            ("F11", "Toggle Fullscreen / Windowed mode anytime"),
            ("ESC", "Pause gameplay or return to previous menu"),
            ("MOUSE + KEYS", "Click buttons or use Enter / Space"),
        ),
    ),
    (
        "CHEAT MODE PANEL (C)",
        "PINK",
        (
            ("C", "Toggle floating Cheat Mode overlay ON / OFF"),
            ("I  /  N", "Invincibility toggle  /  Skip current level"),
            ("P  /  T", "+500 Score Boost  /  Refill level timer"),
            ("S", "Cycle player Speed Boost (1.0x / 1.5x / 2.0x)"),
        ),
    ),
)

KEY_COLOR_NAMES: Dict[str, str] = {
    "CYAN": "CYAN",
    "GOLD": "GOLD",
    "GREEN": "GREEN",
    "PINK": "PINK",
}

PAUSE: List[str] = ["Resume", "Go to menu"]
