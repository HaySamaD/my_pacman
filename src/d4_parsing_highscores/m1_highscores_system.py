"""Manages loading, parsing, updating, and persisting player highscores."""

import json
import os
from typing import Any, Dict, List

from ..d1_helpers import Color, Helper
from ..d2_classes import NameScore


class HigherScore:
    """Handles loading, sorting, updating, and saving top 10 highscores."""

    def __init__(self, highscores_path: str) -> None:
        """Initialize highscore manager, read storage file, and sort top 10."""
        self.highscores_path: str = highscores_path
        self.meta: List[Dict[str, Any]] = Helper().read_highscore_file(
            highscores_path
        )
        self.highscores: List[NameScore] = [
            NameScore.model_validate(item) for item in self.meta
        ]
        self.top_10_scores: List[NameScore] = self._compute_top_10()

    def _compute_top_10(self) -> List[NameScore]:
        """Return top 10 scores sorted descending."""
        return sorted(
            self.highscores, key=lambda x: x.score, reverse=True
        )[:10]

    def add_new_score(self, dict_meta: Dict[str, Any]) -> None:
        """Validate and add a new player score, refreshing top 10."""
        name_score: NameScore = NameScore.model_validate(dict_meta)
        self.highscores.append(name_score)
        self.top_10_scores = self._compute_top_10()
        self.highscores = list(self.top_10_scores)

    def save_top_10_scores(self) -> None:
        """Persist top 10 highscores list to the JSON storage file."""
        self.top_10_scores = self._compute_top_10()
        top_10_scores_dicts: List[Dict[str, Any]] = [
            entry.model_dump() for entry in self.top_10_scores
        ]
        parent = os.path.dirname(self.highscores_path)
        try:
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(self.highscores_path, "w", encoding="utf-8") as f:
                json.dump(top_10_scores_dicts, f, indent=2)
        except OSError as exc:
            print(
                f"{Color().YELLOW}Warning: Could not save highscores to "
                f"'{self.highscores_path}': {exc}{Color().WHITE}"
            )
