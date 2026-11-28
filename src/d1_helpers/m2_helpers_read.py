"""Provides safe UTF-8 reading of configuration and highscore JSON files."""

import json
from typing import Any, Dict, List

from .m1_colors_RGB import Color


class Helper:
    """Handles safe reading of JSON configuration and highscore files."""

    def read_config_file(self, file_path: str) -> str:
        """Read configuration file and return its content as a string."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content: str = f.read()
            return content
        except OSError:
            raise Exception(
                f"{Color().RED}❌Error: '{file_path}' not exist or "
                f"access denied{Color().WHITE}"
            )

    def read_highscore_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Load highscore JSON file and return list of score dictionaries."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content: Any = json.load(f)
                if not isinstance(content, list):
                    return []
                return [item for item in content if isinstance(item, dict)]
        except OSError:
            print(
                f"\n{Color().YELLOW}Note: '{file_path}' not found; "
                f"starting with empty highscores.{Color().WHITE}"
            )
            return []
        except json.JSONDecodeError:
            print(
                f"\n{Color().YELLOW}Warning: {file_path}: invalid JSON syntax"
                f"{Color().GREEN} -> starting with empty highscores."
                f"{Color().WHITE}"
            )
            return []
