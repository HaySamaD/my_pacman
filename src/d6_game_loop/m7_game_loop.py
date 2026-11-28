"""Core game loop orchestrator with adaptive sizing and F11 fullscreen."""

from typing import Optional, Tuple

import pygame

from ..d1_helpers import SoundEngine
from ..d2_classes import Config, GameState
from ..d3_parsing_config_file import SettingsManager
from ..d4_parsing_highscores import HigherScore
from ..d5_display import (
    DifficultySelectPage,
    Gameplay,
    HighscoresPage,
    HUD,
    InstructionsPage,
    LossPage,
    MainPage,
    PausePage,
    Printer,
    SettingsPage,
    WinPage,
)
from .m1_menu_events import MenuEvent
from .m2_highscores_events import HighScoresEvent
from .m3_instructions_events import InstructionsEvents
from .m4_play_events import PlayEvent
from .m5_pause_events import PauseEvent
from .m6_win_loss_events import WinLossEvent
from .m8_difficulty_events import DifficultyEvent
from .m9_settings_events import SettingsEvent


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
        settings: Optional[SettingsManager] = None,
        sound: Optional[SoundEngine] = None,
    ) -> None:
        """Initialize Pygame resizable window, fonts, and subsystems."""
        self.config: Config = config
        self.highscores_obj: HigherScore = highscores_obj
        self.game_state: GameState = game_state
        self.nbr_levels: int = nbr_levels
        self.settings: SettingsManager = (
            settings if settings is not None else SettingsManager()
        )
        self.sound: SoundEngine = (
            sound
            if sound is not None
            else SoundEngine(
                enabled=self.settings.sfx_enabled,
                volume=self.settings.sfx_volume,
            )
        )
        self.width, self.height = resolution

        pygame.init()
        self._desktop_size: Tuple[int, int] = self._detect_desktop_size()
        preset = self.settings.parse_resolution_preset()
        if preset is not None:
            dw, dh = self._desktop_size
            self.width = max(self.MIN_WIDTH, min(preset[0], dw))
            self.height = max(self.MIN_HEIGHT, min(preset[1], dh))
        self._windowed_size: Tuple[int, int] = (self.width, self.height)
        self._is_fullscreen: bool = self.settings.display_mode == "Fullscreen"

        pygame.display.set_caption("Pac-Man Arcade")
        if self._is_fullscreen:
            fw, fh = self._desktop_size
            self.width, self.height = fw, fh
            self.screen = pygame.display.set_mode(
                (fw, fh), pygame.FULLSCREEN
            )
        else:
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
        self._difficulty_page: Optional[DifficultySelectPage] = None
        self._settings_page: Optional[SettingsPage] = None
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
        self._difficulty_page = DifficultySelectPage(
            self.screen,
            self.title_font,
            self.content_font,
            self.p,
            self.config,
            res,
        )
        self._settings_page = SettingsPage(
            self.screen,
            self.title_font,
            self.content_font,
            self.p,
            self.settings,
            res,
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
            self.screen,
            self.config,
            self.game_state,
            settings=self.settings,
            sound=self.sound,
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
        if self._difficulty_page is not None:
            self._difficulty_page.on_resize(
                self.screen, self.title_font, self.content_font, res
            )
        if self._settings_page is not None:
            self._settings_page.on_resize(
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
        self.settings.display_mode = (
            "Fullscreen" if self._is_fullscreen else "Windowed"
        )
        self.settings.save()
        self.on_resize(self.screen.get_width(), self.screen.get_height())

    def _apply_video_settings(self) -> None:
        """Apply display mode and resolution preset from SettingsManager."""
        want_fs = self.settings.display_mode == "Fullscreen"
        preset = self.settings.parse_resolution_preset()
        if want_fs:
            if not self._is_fullscreen:
                self._windowed_size = (self.width, self.height)
            fw, fh = self._desktop_size
            self.screen = pygame.display.set_mode(
                (fw, fh), pygame.FULLSCREEN
            )
            self._is_fullscreen = True
        else:
            dw, dh = self._desktop_size
            if preset is not None:
                ww = max(self.MIN_WIDTH, min(preset[0], dw))
                wh = max(self.MIN_HEIGHT, min(preset[1], dh))
            else:
                ww = max(self.MIN_WIDTH, min(int(dw * 0.86), dw))
                wh = max(self.MIN_HEIGHT, min(int(dh * 0.86), dh))
            self._windowed_size = (ww, wh)
            if self._is_fullscreen:
                pygame.display.set_mode((ww, wh), 0)
            self.screen = pygame.display.set_mode(
                (ww, wh), pygame.RESIZABLE
            )
            self._is_fullscreen = False
        self.on_resize(self.screen.get_width(), self.screen.get_height())

    def _apply_audio_settings(self) -> None:
        """Sync SoundEngine with SettingsManager audio values."""
        self.sound.apply_settings(
            self.settings.sfx_enabled, self.settings.sfx_volume
        )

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

    def _render_hud(self) -> None:
        """Draw active HUD with dash bar, mode, mission, and zone status."""
        assert self._hud is not None
        assert self._gameplay_page is not None
        gp = self._gameplay_page
        mis_text, mis_col = gp.hud_mission_status()
        self._hud.print_hud(
            cheat_enabled=gp.cheat.is_enabled,
            cheat_panel_visible=gp.cheat.panel_visible,
            invincible=gp.cheat.invinc_mode,
            frightened_sec=gp.max_frightened_seconds(),
            speed_multiplier=gp.cheat.speed_multiplier,
            zone_seconds=gp.zone_seconds_left(),
            zone_warning=gp.is_zone_warning(),
            difficulty_name=gp.difficulty.name,
            difficulty_color=gp.difficulty.accent_color,
            dash_ratio=gp.dash_ready_ratio(),
            dash_active=gp.player.dash_active_timer > 0.0,
            power_ratio=gp.power_ready_ratio(),
            mode_text=gp.hud_mode_text(),
            mission_text=mis_text,
            mission_color=mis_col,
            shield_active=gp.shield_active,
            freeze_sec=(
                int(gp.freeze_timer + 0.999)
                if gp.freeze_timer > 0.0
                else 0
            ),
            magnet_sec=(
                int(gp.magnet_timer + 0.999)
                if gp.magnet_timer > 0.0
                else 0
            ),
        )

    def game_loop(self) -> None:
        """Run the main application loop at 60 FPS target."""
        self._init_pages()
        assert self._main_page is not None
        assert self._difficulty_page is not None
        assert self._settings_page is not None
        assert self._highscore_page is not None
        assert self._instruction_page is not None
        assert self._hud is not None
        assert self._pause_page is not None
        assert self._loss_page is not None
        assert self._win_page is not None
        assert self._gameplay_page is not None

        menu_event_obj = MenuEvent(self._main_page, self.game_state)
        difficulty_event_obj = DifficultyEvent(
            self._difficulty_page, self.game_state
        )
        settings_event_obj = SettingsEvent(
            self._settings_page, self.game_state
        )
        highscore_event_obj = HighScoresEvent(
            self.game_state, self._highscore_page
        )
        instruction_event_obj = InstructionsEvents(
            self._instruction_page, self.game_state
        )
        play_event_obj = PlayEvent(self.game_state, self.nbr_levels)
        pause_event_obj = PauseEvent(self._pause_page, self.game_state)
        self._win_loss_event = WinLossEvent(
            self.highscores_obj,
            self.game_state,
            self.height,
            win_page=self._win_page,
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
                fs_key = self.settings.controls.get("fullscreen", pygame.K_F11)
                if (
                    event.type == pygame.KEYDOWN
                    and event.key in (fs_key, pygame.K_F11)
                    and not (
                        self.game_state.status == "SETTINGS"
                        and (
                            self._settings_page.awaiting_bind_action
                            is not None
                        )
                    )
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
                    if self.game_state.status == "SETTINGS":
                        settings_event_obj.return_status = "MENU"
                elif status == "DIFFICULTY":
                    difficulty_event_obj.run_event(event, self._gameplay_page)
                elif status == "SETTINGS":
                    apply_vid, apply_aud = settings_event_obj.run_event(event)
                    if apply_vid:
                        self._apply_video_settings()
                    if apply_aud:
                        self._apply_audio_settings()
                elif status == "HIGHSCORES":
                    highscore_event_obj.run_events(event)
                elif status == "INSTRUCTIONS":
                    instruction_event_obj.run_events(event)
                elif status == "PLAY":
                    if (
                        event.type == pygame.MOUSEBUTTONDOWN
                        and event.button == 1
                        and self._gameplay_page.cheat.is_enabled
                        and self._hud.cheat_badge_rect.collidepoint(event.pos)
                    ):
                        self._gameplay_page.cheat.toggle_panel_visibility()
                        continue
                    pause_key = self.settings.controls.get(
                        "pause", pygame.K_ESCAPE
                    )
                    if not play_event_obj.run_event(
                        event, pause_key=pause_key
                    ):
                        self._gameplay_page.handle_event(event)
                elif status == "PAUSE":
                    pause_event_obj.run_event(event, self._gameplay_page)
                    if self.game_state.status == "SETTINGS":
                        settings_event_obj.return_status = "PAUSE"
                elif status in ("LOSS", "WIN"):
                    player_name = self._win_loss_event.run_event(
                        event, self._gameplay_page
                    )

            status = self.game_state.status
            if status == "MENU":
                self._main_page.print_main_menu()
            elif status == "DIFFICULTY":
                self._difficulty_page.print_difficulty_page()
            elif status == "SETTINGS":
                self._settings_page.print_settings_page()
            elif status == "HIGHSCORES":
                self._highscore_page.print_highscores_page()
            elif status == "INSTRUCTIONS":
                self._instruction_page.print_instruction_page()
            elif status == "PLAY":
                self._gameplay_page.update_and_render(dt)
                if self.game_state.status == "PLAY":
                    self._render_hud()
            elif status == "PAUSE":
                self._gameplay_page.render_only()
                self._render_hud()
                self._pause_page.print_pause_page()
            elif status == "LOSS":
                self._loss_page.print_loss_page(player_name)
            elif status == "WIN":
                self._win_page.print_win_page(player_name)

            pygame.display.flip()
            fps_cap = self.settings.fps_limit
            raw_dt = (
                self.clock.tick(fps_cap)
                if fps_cap > 0
                else self.clock.tick()
            ) / 1000.0
            dt = max(0.001, min(raw_dt, 0.1))

        pygame.quit()
