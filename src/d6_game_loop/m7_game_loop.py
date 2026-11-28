"""Core game loop orchestrator with adaptive sizing and F11 fullscreen."""

from typing import Optional, Tuple

import pygame

from ..d2_classes import Config, GameState
from ..d4_parsing_highscores import HigherScore
from ..d5_display import (
    Gameplay,
    HighscoresPage,
    HUD,
    InstructionsPage,
    LossPage,
    MainPage,
    PausePage,
    Printer,
    WinPage,
)
from .m1_menu_events import MenuEvent
from .m2_highscores_events import HighScoresEvent
from .m3_instructions_events import InstructionsEvents
from .m4_play_events import PlayEvent
from .m5_pause_events import PauseEvent
from .m6_win_loss_events import WinLossEvent


class GameLoop:
    """Manages application execution, resizing, fullscreen, and rendering."""

    MIN_WIDTH: int = 640
    MIN_HEIGHT: int = 480

    def __init__(
        self,
        config: Config,
        highscores_obj: HigherScore,
        game_state: GameState,
        nbr_levels: int,
        resolution: Tuple[int, int],
    ) -> None:
        """Initialize Pygame resizable window, fonts, and subsystems."""
        self.config: Config = config
        self.highscores_obj: HigherScore = highscores_obj
        self.game_state: GameState = game_state
        self.nbr_levels: int = nbr_levels
        self.width, self.height = resolution

        pygame.init()
        self._desktop_size: Tuple[int, int] = self._detect_desktop_size()
        self._windowed_size: Tuple[int, int] = (self.width, self.height)
        self._is_fullscreen: bool = False

        pygame.display.set_caption("Pac-Man Arcade")
        self.screen = pygame.display.set_mode(
            (self.width, self.height), pygame.RESIZABLE
        )
        self.clock = pygame.time.Clock()

        self.title_font, self.content_font = self._make_fonts(self.height)
        self.p: Printer = Printer(
            self.screen,
            self.title_font,
            self.content_font,
            (self.width, self.height),
        )

        self._main_page: Optional[MainPage] = None
        self._highscore_page: Optional[HighscoresPage] = None
        self._instruction_page: Optional[InstructionsPage] = None
        self._hud: Optional[HUD] = None
        self._pause_page: Optional[PausePage] = None
        self._loss_page: Optional[LossPage] = None
        self._win_page: Optional[WinPage] = None
        self._gameplay_page: Optional[Gameplay] = None
        self._win_loss_event: Optional[WinLossEvent] = None

    def _detect_desktop_size(self) -> Tuple[int, int]:
        """Detect native monitor resolution for fullscreen toggling."""
        try:
            sizes = pygame.display.get_desktop_sizes()
            if sizes and sizes[0][0] > 0 and sizes[0][1] > 0:
                return (int(sizes[0][0]), int(sizes[0][1]))
        except (pygame.error, AttributeError):
            pass
        try:
            info = pygame.display.Info()
            if info.current_w > 0 and info.current_h > 0:
                return (int(info.current_w), int(info.current_h))
        except pygame.error:
            pass
        return (self.width, self.height)

    def _make_fonts(
        self, height: int
    ) -> Tuple[pygame.font.Font, pygame.font.Font]:
        """Create proportionally scaled title and content fonts."""
        title_sz = max(44, min(135, int(height * 0.125)))
        content_sz = max(20, min(38, int(height * 0.034)))
        return (
            pygame.font.Font(None, title_sz),
            pygame.font.Font(None, content_sz),
        )

    def _init_pages(self) -> None:
        """Instantiate all UI pages and gameplay facade."""
        res = (self.width, self.height)
        self._main_page = MainPage(
            self.screen, self.title_font, self.content_font, self.p, res
        )
        self._highscore_page = HighscoresPage(
            self.highscores_obj,
            self.screen,
            self.title_font,
            self.content_font,
            self.p,
            res,
        )
        self._instruction_page = InstructionsPage(
            self.screen,
            self.title_font,
            self.content_font,
            self.p,
            None,
            res,
        )
        self._hud = HUD(
            self.game_state,
            self.screen,
            self.title_font,
            self.content_font,
            self.p,
            res,
            total_levels=self.nbr_levels,
        )
        self._pause_page = PausePage(
            self.screen, self.title_font, self.content_font, self.p, res
        )
        self._loss_page = LossPage(
            self.screen,
            self.title_font,
            self.content_font,
            self.game_state,
            self.p,
            res,
        )
        self._win_page = WinPage(
            self.screen,
            self.title_font,
            self.content_font,
            self.game_state,
            self.p,
            res,
        )
        self._gameplay_page = Gameplay(
            self.screen, self.config, self.game_state
        )

    def on_resize(self, new_width: int, new_height: int) -> None:
        """Reflow UI pages and active gameplay layout without resetting."""
        nw = max(self.MIN_WIDTH, new_width)
        nh = max(self.MIN_HEIGHT, new_height)
        self.width, self.height = nw, nh
        res = (nw, nh)
        self.title_font, self.content_font = self._make_fonts(nh)
        self.p.on_resize(self.screen, self.title_font, self.content_font, res)

        if self._main_page is not None:
            self._main_page.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._highscore_page is not None:
            self._highscore_page.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._instruction_page is not None:
            self._instruction_page.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._hud is not None:
            self._hud.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._pause_page is not None:
            self._pause_page.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._loss_page is not None:
            self._loss_page.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._win_page is not None:
            self._win_page.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._gameplay_page is not None:
            self._gameplay_page.on_resize(self.screen)
        if self._win_loss_event is not None:
            self._win_loss_event.height = nh

    def toggle_fullscreen(self) -> None:
        """Toggle smoothly between windowed resizable mode and fullscreen."""
        if not self._is_fullscreen:
            self._windowed_size = (self.width, self.height)
            fw, fh = self._desktop_size
            self.screen = pygame.display.set_mode(
                (fw, fh), pygame.FULLSCREEN
            )
            self._is_fullscreen = True
        else:
            ww, wh = self._windowed_size
            pygame.display.set_mode((ww, wh), 0)
            self.screen = pygame.display.set_mode(
                (ww, wh), pygame.RESIZABLE
            )
            self._is_fullscreen = False
        self.on_resize(self.screen.get_width(), self.screen.get_height())

    def _handle_window_resize_event(self, req_w: int, req_h: int) -> None:
        """Apply user window resize in windowed mode without recursion."""
        if self._is_fullscreen:
            return
        nw = max(self.MIN_WIDTH, req_w)
        nh = max(self.MIN_HEIGHT, req_h)
        if (nw, nh) == (self.width, self.height):
            return
        self._windowed_size = (nw, nh)
        self.screen = pygame.display.set_mode((nw, nh), pygame.RESIZABLE)
        self.on_resize(nw, nh)

    def game_loop(self) -> None:
        """Run the main application loop at 60 FPS target."""
        self._init_pages()
        assert self._main_page is not None
        assert self._highscore_page is not None
        assert self._instruction_page is not None
        assert self._hud is not None
        assert self._pause_page is not None
        assert self._loss_page is not None
        assert self._win_page is not None
        assert self._gameplay_page is not None

        menu_event_obj = MenuEvent(self._main_page, self.game_state)
        highscore_event_obj = HighScoresEvent(
            self.game_state, self._highscore_page
        )
        instruction_event_obj = InstructionsEvents(
            self._instruction_page, self.game_state
        )
        play_event_obj = PlayEvent(self.game_state, self.nbr_levels)
        pause_event_obj = PauseEvent(self._pause_page, self.game_state)
        self._win_loss_event = WinLossEvent(
            self.highscores_obj, self.game_state, self.height
        )

        running: bool = True
        player_name: str = ""
        dt: float = 1.0 / 60.0

        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                    break
                if event.type == pygame.VIDEORESIZE:
                    self._handle_window_resize_event(event.w, event.h)
                    continue
                if (
                    event.type == pygame.KEYDOWN
                    and event.key == pygame.K_F11
                ):
                    self.toggle_fullscreen()
                    continue
                if event.type not in (
                    pygame.KEYDOWN,
                    pygame.MOUSEMOTION,
                    pygame.MOUSEBUTTONDOWN,
                ):
                    continue

                status = self.game_state.status
                if status == "MENU":
                    running = menu_event_obj.run_event(
                        event, running, self._gameplay_page
                    )
                elif status == "HIGHSCORES":
                    highscore_event_obj.run_events(event)
                elif status == "INSTRUCTIONS":
                    instruction_event_obj.run_events(event)
                elif status == "PLAY":
                    if not play_event_obj.run_event(event):
                        self._gameplay_page.handle_event(event)
                elif status == "PAUSE":
                    pause_event_obj.run_event(event, self._gameplay_page)
                elif status in ("LOSS", "WIN"):
                    player_name = self._win_loss_event.run_event(event)

            status = self.game_state.status
            if status == "MENU":
                self._main_page.print_main_menu()
            elif status == "HIGHSCORES":
                self._highscore_page.print_highscores_page()
            elif status == "INSTRUCTIONS":
                self._instruction_page.print_instruction_page()
            elif status == "PLAY":
                self._gameplay_page.update_and_render(dt)
                if self.game_state.status == "PLAY":
                    self._hud.print_hud(
                        cheat_enabled=self._gameplay_page.cheat.is_enabled,
                        invincible=self._gameplay_page.cheat.invinc_mode,
                        frightened_sec=(
                            self._gameplay_page.max_frightened_seconds()
                        ),
                        speed_multiplier=(
                            self._gameplay_page.cheat.speed_multiplier
                        ),
                    )
            elif status == "PAUSE":
                self._gameplay_page.render_only()
                self._hud.print_hud(
                    cheat_enabled=self._gameplay_page.cheat.is_enabled,
                    invincible=self._gameplay_page.cheat.invinc_mode,
                    frightened_sec=(
                        self._gameplay_page.max_frightened_seconds()
                    ),
                    speed_multiplier=(
                        self._gameplay_page.cheat.speed_multiplier
                    ),
                )
                self._pause_page.print_pause_page()
            elif status == "LOSS":
                self._loss_page.print_loss_page(player_name)
            elif status == "WIN":
                self._win_page.print_win_page(player_name)

            pygame.display.flip()
            dt = self.clock.tick(60) / 1000.0

        pygame.quit()
