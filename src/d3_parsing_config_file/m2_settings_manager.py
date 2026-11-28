"""Persistent user settings manager for Controls, Video, and Audio/FX."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pygame

from ..d1_helpers import resolve_settings_path

ACTION_LABELS: Tuple[Tuple[str, str], ...] = (
    ("move_up", "Move Up"),
    ("move_down", "Move Down"),
    ("move_left", "Move Left"),
    ("move_right", "Move Right"),
    ("dash", "Dash"),
    ("pause", "Pause / Back"),
    ("fullscreen", "Toggle Fullscreen"),
    ("cheat_toggle", "Toggle Cheat Mode"),
    ("cheat_hide", "Hide/Show Cheat Panel"),
)

DEFAULT_CONTROLS: Dict[str, int] = {
    "move_up": pygame.K_UP,
    "move_down": pygame.K_DOWN,
    "move_left": pygame.K_LEFT,
    "move_right": pygame.K_RIGHT,
    "dash": pygame.K_SPACE,
    "pause": pygame.K_ESCAPE,
    "fullscreen": pygame.K_F11,
    "cheat_toggle": pygame.K_c,
    "cheat_hide": pygame.K_h,
}

RESOLUTION_PRESETS: Tuple[str, ...] = (
    "Auto Desktop",
    "1920x1080",
    "1600x900",
    "1366x768",
    "1280x720",
    "1024x768",
)

FPS_OPTIONS: Tuple[int, ...] = (30, 60, 120, 0)
QUALITY_OPTIONS: Tuple[str, ...] = ("High FX", "Low-Spec")
DISPLAY_MODE_OPTIONS: Tuple[str, ...] = ("Windowed", "Fullscreen")


class SettingsManager:
    """Loads, validates, mutates, and persists user settings to JSON."""

    def __init__(self, settings_path: Optional[str] = None) -> None:
        """Initialize settings from disk or safe defaults."""
        self.path: Path = Path(
            settings_path or resolve_settings_path("settings.json")
        )
        self.controls: Dict[str, int] = dict(DEFAULT_CONTROLS)
        self.display_mode: str = "Windowed"
        self.resolution_preset: str = "Auto Desktop"
        self.fps_limit: int = 60
        self.quality: str = "High FX"
        self.sfx_enabled: bool = True
        self.sfx_volume: float = 0.7
        self.screen_fx: bool = True
        self.load()

    def load(self) -> None:
        """Read settings.json safely, falling back on missing/invalid keys."""
        if not self.path.is_file():
            return
        try:
            raw: Any = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(raw, dict):
            return

        raw_ctrl = raw.get("controls", {})
        if isinstance(raw_ctrl, dict):
            used: set[int] = set()
            for action, default_key in DEFAULT_CONTROLS.items():
                val = raw_ctrl.get(action, default_key)
                if (
                    isinstance(val, int)
                    and not isinstance(val, bool)
                    and val > 0
                    and val not in used
                ):
                    self.controls[action] = val
                    used.add(val)

        dm = raw.get("display_mode", "Windowed")
        if dm in DISPLAY_MODE_OPTIONS:
            self.display_mode = dm

        rp = raw.get("resolution_preset", "Auto Desktop")
        if rp in RESOLUTION_PRESETS:
            self.resolution_preset = rp

        fps = raw.get("fps_limit", 60)
        if fps in FPS_OPTIONS and not isinstance(fps, bool):
            self.fps_limit = int(fps)

        qual = raw.get("quality", "High FX")
        if qual in QUALITY_OPTIONS:
            self.quality = qual

        sfx_on = raw.get("sfx_enabled", True)
        if isinstance(sfx_on, bool):
            self.sfx_enabled = sfx_on

        vol = raw.get("sfx_volume", 0.7)
        if isinstance(vol, (int, float)) and not isinstance(vol, bool):
            self.sfx_volume = max(0.0, min(1.0, float(vol)))

        fx = raw.get("screen_fx", True)
        if isinstance(fx, bool):
            self.screen_fx = fx

    def save(self) -> None:
        """Persist current settings cleanly to JSON."""
        data = {
            "controls": dict(self.controls),
            "display_mode": self.display_mode,
            "resolution_preset": self.resolution_preset,
            "fps_limit": self.fps_limit,
            "quality": self.quality,
            "sfx_enabled": self.sfx_enabled,
            "sfx_volume": round(self.sfx_volume, 2),
            "screen_fx": self.screen_fx,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(data, indent=2), encoding="utf-8"
            )
        except OSError:
            pass

    @property
    def is_low_spec(self) -> bool:
        """Return True when Low-Spec / Potato Mode graphics are active."""
        return self.quality == "Low-Spec"

    def key_name(self, action: str) -> str:
        """Return human-readable key name for an action."""
        code = self.controls.get(action, DEFAULT_CONTROLS.get(action, 0))
        name = pygame.key.name(code)
        return name.upper() if name else f"KEY {code}"

    def set_keybind(self, action: str, new_key: int) -> Tuple[bool, str]:
        """Assign new_key to action, rejecting duplicate key conflicts."""
        if action not in self.controls or new_key <= 0:
            return False, "Invalid key."
        for other_action, bound_key in self.controls.items():
            if other_action != action and bound_key == new_key:
                lbl = dict(ACTION_LABELS).get(other_action, other_action)
                return False, f"Conflict: already bound to {lbl}!"
        self.controls[action] = new_key
        self.save()
        return True, f"Bound to {self.key_name(action)}"

    def reset_default_keys(self) -> None:
        """Restore all keybindings to their arcade defaults."""
        self.controls = dict(DEFAULT_CONTROLS)
        self.save()

    def reset_all_defaults(self) -> None:
        """Restore Controls, Video, and Audio/FX settings to defaults."""
        self.controls = dict(DEFAULT_CONTROLS)
        self.display_mode = "Windowed"
        self.resolution_preset = "Auto Desktop"
        self.fps_limit = 60
        self.quality = "High FX"
        self.sfx_enabled = True
        self.sfx_volume = 0.7
        self.screen_fx = True
        self.save()

    def parse_resolution_preset(self) -> Optional[Tuple[int, int]]:
        """Return (w, h) tuple for fixed presets, or None for Auto."""
        if self.resolution_preset == "Auto Desktop":
            return None
        parts = self.resolution_preset.split("x")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            return (int(parts[0]), int(parts[1]))
        return None

    def cycle_option(
        self, current: Any, options: Tuple[Any, ...], step: int
    ) -> Any:
        """Cycle forward/backward through a tuple of discrete options."""
        try:
            idx = options.index(current)
        except ValueError:
            idx = 0
        return options[(idx + step) % len(options)]

    def get_key_actions_list(self) -> List[Tuple[str, str]]:
        """Return ordered list of (action_id, display_label)."""
        return list(ACTION_LABELS)
