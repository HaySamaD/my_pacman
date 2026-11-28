"""
    Package initialization for d2_parsing_config_file module.

    Exports the Parser class for loading and validating config file.
"""

from .m1_config_parser import Parser
from .m2_settings_manager import (
    ACTION_LABELS,
    DISPLAY_MODE_OPTIONS,
    FPS_OPTIONS,
    QUALITY_OPTIONS,
    RESOLUTION_PRESETS,
    SettingsManager,
)

__all__ = [
    "Parser",
    "SettingsManager",
    "ACTION_LABELS",
    "DISPLAY_MODE_OPTIONS",
    "FPS_OPTIONS",
    "QUALITY_OPTIONS",
    "RESOLUTION_PRESETS",
]
