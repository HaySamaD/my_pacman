"""Handles reading configuration files, stripping comments, and validation."""

import json
import os
from typing import Any, Dict, List, Optional

from ..d1_helpers import Color, DEFAULT_CONFIG, Helper
from ..d2_classes import Config


class Parser:
    """Parses and validates game configuration files into Config objects."""

    def __init__(self, config_path: Optional[str] = None) -> None:
        """Initialize parser from file path or DEFAULT_CONFIG when None."""
        self.config_path: str = config_path or ""
        if config_path is None:
            self.config_txt: str = ""
            self.net_txt: str = ""
            self.conf_dic: Dict[str, Any] = dict(DEFAULT_CONFIG)
        else:
            self.config_txt = Helper().read_config_file(config_path)
            self.net_txt = self.skip_comments()
            self.conf_dic = self.str_to_dict()
        self.conf_obj: Config = self.create_config_obj()

    def skip_comments(self) -> str:
        """Remove lines starting with '#' comments from raw config text."""
        lines: List[str] = self.config_txt.splitlines()
        res: List[str] = []
        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            res.append(stripped)
        return "\n".join(res)

    def str_to_dict(self) -> Dict[str, Any]:
        """Parse cleaned configuration text into a dictionary with fallback."""
        try:
            loaded: Any = json.loads(self.net_txt)
        except json.JSONDecodeError:
            print(
                f"{Color().RED}\n❌ JSON syntax: invalid configuration JSON\n"
                f"{Color().GREEN}switching to default config data ...\n"
                f"{Color().WHITE}"
            )
            return dict(DEFAULT_CONFIG)

        if not isinstance(loaded, dict):
            print(
                f"\n{Color().YELLOW}the config is not a dictionary.\n"
                f"{Color().GREEN}default config is added{Color().WHITE}\n"
            )
            return dict(DEFAULT_CONFIG)

        conf_dic: Dict[str, Any] = loaded
        cfg_name = (
            os.path.basename(self.config_path) if self.config_path else ""
        )
        hs_name = conf_dic.get("highscore_filename", None)
        if isinstance(hs_name, str) and os.path.basename(hs_name) == cfg_name:
            print(
                f"{Color().YELLOW}\n❌ highscore_filename: matches config file"
                f"\n{Color().GREEN}switching to default:"
                f"{Color().WHITE} highscore_filename --> 'highscores.json'"
            )
            conf_dic["highscore_filename"] = "highscores.json"

        return conf_dic

    def create_config_obj(self) -> Config:
        """Validate configuration dictionary and return Config instance."""
        if not isinstance(self.conf_dic, dict):
            self.conf_dic = dict(DEFAULT_CONFIG)
        return Config.model_validate(self.conf_dic)
