"""Provides cached title and formatted text rendering onto Pygame surfaces."""

from typing import Any, Dict, Optional, Tuple

from pygame import font, Surface


class Printer:
    """Handles drawing cached titles and text strings on the display screen."""

    MAX_CACHE: int = 256

    def __init__(
        self,
        screen: Any,
        title_font: font.Font,
        text_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize printer with display surface, fonts, and resolution."""
        self.screen: Any = screen
        self.title_font: font.Font = title_font
        self.text_font: font.Font = text_font
        self.width, self.height = resolution
        self._cache: Dict[
            Tuple[
                int,
                str,
                Tuple[int, int, int],
                Optional[Tuple[int, int, int]],
            ],
            Surface,
        ] = {}

    def on_resize(
        self,
        screen: Any,
        title_font: font.Font,
        text_font: font.Font,
        resolution: Tuple[int, int],
    ) -> None:
        """Update target surface, scaled fonts, and clear text cache."""
        self.screen = screen
        self.title_font = title_font
        self.text_font = text_font
        self.width, self.height = resolution
        self._cache.clear()

    def render_cached(
        self,
        font_obj: font.Font,
        content: str,
        color: Tuple[int, int, int],
        background: Optional[Tuple[int, int, int]] = None,
    ) -> Surface:
        """Render or return cached text surface for the font and style."""
        key = (id(font_obj), content, color, background)
        surf = self._cache.get(key)
        if surf is None:
            if len(self._cache) >= self.MAX_CACHE:
                self._cache.clear()
            if background is not None:
                surf = font_obj.render(content, True, color, background)
            else:
                surf = font_obj.render(content, True, color)
            self._cache[key] = surf
        return surf

    def print_title(
        self,
        content: str,
        color: Tuple[int, int, int],
        background: Optional[Tuple[int, int, int]] = None,
        y_ratio: float = 0.06,
    ) -> None:
        """Render and center a title string near the top of the screen."""
        text = self.render_cached(self.title_font, content, color, background)
        x: float = (self.width - text.get_width()) / 2
        y: float = self.height * y_ratio
        self.screen.blit(text, (x, y))

    def print_text(
        self,
        content: str,
        coord: Tuple[float, float],
        color: Tuple[int, int, int],
        background: Optional[Tuple[int, int, int]] = None,
        center_text: bool = False,
    ) -> None:
        """Render text string at coordinates with optional centering."""
        x, y = coord
        text = self.render_cached(self.text_font, content, color, background)
        if center_text:
            x = (self.width - text.get_width()) / 2
        self.screen.blit(text, (x, y))
