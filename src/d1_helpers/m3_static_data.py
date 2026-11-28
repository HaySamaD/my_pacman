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

MENU: List[str] = [
    "Start Game",
    "Settings",
    "View Highscores",
    "Instructions",
    "Exit",
]

INSTRUCTIONS: List[str] = [
    "CONTROLS & GAME INSTRUCTIONS",
    "1. Movement: Arrows/WASD (corner buffer) + SPACE/SHIFT to Dash.",
    "2. Objectives: Random Modes (Dots, 3 Keys+Door, Survive) & L10 Zone.",
    "3. Power & Tunnels: Timed Super-Pacgums; Warp Tunnels slow ghosts.",
    "4. Missions & Endless: Side missions + beat L10 for Endless Mode.",
    "4. Display & Navigation: F11 toggles Fullscreen; ESC pauses or returns.",
    "   Mouse & keyboard are supported across menus and panels.",
    "5. Cheat Mode (C): I Invincibility | N Skip Level | P +500 Score | "
    "T Refill Timer | S Speed Boost.",
]

INSTRUCTION_SECTIONS: Tuple[
    Tuple[str, str, Tuple[Tuple[str, str], ...]], ...
] = (
    (
        "MOVEMENT & CORNERING",
        "CYAN",
        (
            ("ARROWS / WASD", "Smooth directional movement"),
            ("CORNER BUFFER", "Turn early before corners (120ms)"),
            ("STRICT GHOSTS", "Ghosts turn at centers; out-corner!"),
        ),
    ),
    (
        "DASH & WARP TUNNELS",
        "GOLD",
        (
            ("SPACE / SHIFT", "Dash burst (1.85x speed for 0.50s)"),
            ("COOLDOWN BAR", "Scales 4.0s-6.5s by difficulty tier"),
            ("WARP TUNNELS", "Edge portals wrap & slow ghosts 45%"),
        ),
    ),
    (
        "DISPLAY & NAVIGATION",
        "GREEN",
        (
            ("F11", "Toggle Fullscreen / Windowed anytime"),
            ("ESC", "Pause gameplay or return to menu"),
            ("MOUSE + KEYS", "Full mouse & keyboard menu support"),
        ),
    ),
    (
        "ADAPTIVE GHOST AI",
        "PINK",
        (
            ("CONTINUOUS", "Zero scatter waves; always tactical"),
            ("HABIT LEARN", "Ghosts learn turns & escape routes"),
            ("4 ROLES", "Blinky, Pinky, Inky & Clyde team up"),
        ),
    ),
)

INSTRUCTION_PAGES: Tuple[
    Tuple[str, Tuple[Tuple[str, str, Tuple[Tuple[str, str], ...]], ...]], ...
] = (
    ("Controls & Escape Mechanics", INSTRUCTION_SECTIONS),
    (
        "Win Modes, Level 10 & Endless",
        (
            (
                "MODE A: POINT COLLECTION",
                "GOLD",
                (
                    ("OBJECTIVE", "Eat all regular Pacgums on the maze"),
                    ("SHRINKING L1-9", "Mazes step 46x22 down to 16x10"),
                    ("DENSITY CURVE", "Pacgum count rises every level"),
                ),
            ),
            (
                "MODE B: KEYS & ESCAPE",
                "CYAN",
                (
                    ("3 KEYS", "Collect all 3 golden keys on the map"),
                    ("ESCAPE DOOR", "Spawns farthest & most contested"),
                    ("OVERDRIVE", "Ghosts boost speed to guard exit!"),
                ),
            ),
            (
                "MODE C: SURVIVAL MODE",
                "GREEN",
                (
                    ("SURVIVE", "Outlast the 35s-50s countdown timer"),
                    ("DOT BONUS", "Each Pacgum cuts -0.5s off timer"),
                    ("DASH CHARGE", "Each Pacgum recharges Dash -0.5s"),
                ),
            ),
            (
                "L10 ZONE & ENDLESS",
                "PINK",
                (
                    ("L10 FINALE", "46x22 PUBG-style shrinking storm"),
                    ("STORM EDGE", "Lethal on Hard / Nightmare / Ultra"),
                    ("ENDLESS L11+", "Beat L10 for 1.5x, 2.0x+ runs"),
                ),
            ),
        ),
    ),
    (
        "Side Missions, Power & Cheats",
        (
            (
                "SIDE MISSIONS (+500 & +10s)",
                "GREEN",
                (
                    ("SPEEDRUN", "Clear level above target time left"),
                    ("GHOST HUNTER", "Eat 2-3 ghosts in 1 power window"),
                    ("UNTOUCHABLE", "Zero lives lost & zero Dashes used"),
                ),
            ),
            (
                "TIMED SUPER-PACGUMS",
                "GOLD",
                (
                    ("BATCH OF 4", "4 orbs spawn together on cooldown"),
                    ("EAT 1 -> CLEAR", "Eating 1 clears rest & resets timer"),
                    ("L10 STORM", "Relocates Easy/Norm; vanishes Hard"),
                ),
            ),
            (
                "BONUS POWER-UPS",
                "PINK",
                (
                    ("SHIELD", "Persistent armor; absorbs 1 ghost hit"),
                    ("FREEZE ORB", "Freezes all active ghosts for 4.0s"),
                    ("MAGNET ORB", "Pulls nearby Pacgums (3 tiles, 6.0s)"),
                ),
            ),
            (
                "CHEAT MODE PANEL [C]",
                "CYAN",
                (
                    ("C  /  H", "Toggle Cheats / Hide-Show Panel"),
                    ("I  /  V  /  G", "Invinc / Speed Boost / AI Paths"),
                    ("N  /  P  /  T", "Skip Level / +500 Score / Max Time"),
                ),
            ),
        ),
    ),
)

KEY_COLOR_NAMES: Dict[str, str] = {
    "CYAN": "CYAN",
    "GOLD": "GOLD",
    "GREEN": "GREEN",
    "PINK": "PINK",
}

PAUSE: List[str] = ["Resume", "Settings", "Go to menu"]
