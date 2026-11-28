"""Unified gameplay facade: movement, adaptive AI, missions, modes, endless."""

import math
import random
from typing import Dict, List, Optional, Set, Tuple

import pygame
from pygame.event import Event

from ...d1_helpers import Rgb, SoundEngine
from ...d2_classes import (
    Config,
    DifficultyProfile,
    Direction,
    GameState,
    Ghost,
    LevelSpec,
    MissionType,
    Player,
    Position,
    TileType,
    WinMode,
    generate_endless_level_spec,
    generate_level_progression,
    get_difficulty_profile,
    pick_random_win_mode,
    pick_side_mission,
)
from ...d3_parsing_config_file import SettingsManager
from .m1_maze_board import CARDINAL, MazeBoard
from .m2_bfs import Bfs, PlayerHabitTracker
from .m4_player import PlayerController
from .m5_ghost import GhostController
from .m6_renderer import Renderer
from .m7_cheat_mode import CheatController


class Gameplay:
    """Single facade class to run and render active Pac-Man gameplay."""

    FIXED_STEP: float = 1.0 / 60.0

    def __init__(
        self,
        screen: pygame.Surface,
        config: Config,
        game_state: GameState,
        difficulty: Optional[DifficultyProfile] = None,
        settings: Optional[SettingsManager] = None,
        sound: Optional[SoundEngine] = None,
    ) -> None:
        """Initialize gameplay subsystems and load initial level."""
        self.screen: pygame.Surface = screen
        self.config: Config = config
        self.game_state: GameState = game_state
        self.settings: SettingsManager = (
            settings if settings is not None else SettingsManager()
        )
        self.sound: SoundEngine = (
            sound if sound is not None else SoundEngine(enabled=False)
        )
        self.difficulty: DifficultyProfile = (
            difficulty
            if difficulty is not None
            else get_difficulty_profile(game_state.difficulty_key)
        )
        self.game_state.difficulty_key = self.difficulty.key
        self.level_specs: List[LevelSpec] = generate_level_progression(
            self.config, self.difficulty
        )
        self.level_max_time: int = self.difficulty.effective_level_time(
            self.config.level_max_time
        )
        self.game_state.lives = self.difficulty.effective_lives(
            self.config.lives
        )
        self.game_state.time_left = self.level_max_time

        self.tile_size: int = 40
        self.speed: int = 2
        self.session_active: bool = True
        self._time_accum: float = 0.0
        self._step_accum: float = 0.0

        self.zone_active: bool = False
        self.zone_timer: float = 0.0
        self.zone_warning_window: float = 3.0
        self.zone_target_w: int = 16
        self.zone_target_h: int = 10
        self.super_spawn_timer: float = (
            self.difficulty.super_pacgum_spawn_interval
            if self.difficulty.super_pacgums_enabled
            else 0.0
        )

        self.shield_active: bool = False
        self.grace_invuln_timer: float = 0.0
        self.freeze_timer: float = 0.0
        self.magnet_timer: float = 0.0
        self.powerup_spawn_timer: float = (
            self.difficulty.powerup_spawn_interval
        )

        self.win_mode: str = WinMode.COLLECT_PACGUMS
        self.keys_total: int = 3
        self.keys_collected: int = 0
        self.survival_timer: float = 0.0
        self.ultimate_overdrive: bool = False

        self.active_mission: str = MissionType.UNTOUCHABLE
        self.mission_completed: bool = False
        self.mission_failed: bool = False
        self.lives_lost_this_level: int = 0
        self._fright_window_eaten: int = 0
        self._prev_player_dir: str = Direction.NONE

        self._pacgum_cluster_target: Optional[Tuple[int, int]] = None
        self._cluster_tick: int = 0

        self.bfs: Bfs = Bfs()
        self.habit_tracker: PlayerHabitTracker = PlayerHabitTracker()
        self.cheat: CheatController = CheatController()
        self.board: MazeBoard = self.make_board(1)
        self.renderer: Renderer = Renderer(
            self.screen, self.board, self.tile_size
        )
        self.tile_size = self.renderer.tile_size
        self.speed = self._speed_for_tile(self.tile_size)
        self.spawn_pos: Tuple[int, int] = self.board.find_spawn_position()
        p_data: Player = Player(
            Position(self.spawn_pos[0], self.spawn_pos[1]),
            Direction.RIGHT,
            True,
        )
        self.player: PlayerController = PlayerController(
            p_data, self.config, self.tile_size, self.speed
        )
        self.player.set_dash_cooldown(self.difficulty.dash_cooldown)
        self._sync_player_speed_multiplier()
        self.ghosts: List[GhostController] = self.create_ghosts()

    def set_difficulty(self, difficulty: DifficultyProfile) -> None:
        """Apply a new difficulty profile and regenerate level curve."""
        self.difficulty = difficulty
        self.game_state.difficulty_key = difficulty.key
        self.level_specs = generate_level_progression(
            self.config, self.difficulty
        )
        self.level_max_time = self.difficulty.effective_level_time(
            self.config.level_max_time
        )
        self.player.set_dash_cooldown(self.difficulty.dash_cooldown)

    def _speed_for_tile(self, tile_size: int) -> int:
        """Choose smooth integer pixel speed compatible with tile_size."""
        return 2 if tile_size >= 24 else 1

    def _sync_player_speed_multiplier(self) -> None:
        """Combine difficulty speed multiplier with cheat boost."""
        mult = self.difficulty.player_speed_mult * self.cheat.speed_multiplier
        self.player.base_speed_multiplier = mult
        self.player.speed_multiplier = mult

    def on_resize(self, screen: pygame.Surface) -> None:
        """Reflow playfield and entity pixel coordinates without resetting."""
        self.screen = screen
        self.renderer.on_resize(screen)
        new_ts = self.renderer.tile_size
        new_speed = self._speed_for_tile(new_ts)
        self.tile_size = new_ts
        self.speed = new_speed
        self.player.rescale_tile_size(new_ts, new_speed)
        self._sync_player_speed_multiplier()
        for ghost in self.ghosts:
            ghost.rescale_tile_size(new_ts, new_speed)
            ghost.normal_speed = max(1, new_speed)
            ghost.frightened_speed = max(1, ghost.normal_speed // 2)
            ghost.eaten_speed = max(
                ghost.normal_speed + 1, ghost.normal_speed * 2
            )
            if ghost.is_eaten:
                ghost.speed = ghost.eaten_speed
            elif ghost.data.is_edible:
                ghost.speed = ghost.frightened_speed
            else:
                ghost.speed = ghost.normal_speed

    def _get_level_spec(self, level_num: int) -> LevelSpec:
        """Return LevelSpec for 1-based level number (supports Endless)."""
        if level_num <= len(self.level_specs):
            idx = max(0, level_num - 1)
            return self.level_specs[idx]
        return generate_endless_level_spec(
            level_num, self.config, self.difficulty
        )

    def make_board(
        self, level_num: int, pacgum_scale: float = 1.0
    ) -> MazeBoard:
        """Build a MazeBoard for the given 1-based level number."""
        spec = self._get_level_spec(level_num)
        seed: int = (
            self.config.seed
            if level_num == 1
            else random.randint(1000, 999999)
        )
        pg_count = max(10, round(spec.target_pacgums * pacgum_scale))
        return MazeBoard(
            spec.width,
            spec.height,
            seed,
            pg_count,
            super_pacgum_count=spec.super_pacgums,
        )

    def create_ghosts(self) -> List[GhostController]:
        """Instantiate the 4 arcade ghosts in their respective corners."""
        names: Tuple[str, ...] = ("blinky", "pinky", "inky", "clyde")
        result: List[GhostController] = []
        for idx, name in enumerate(names):
            cx, cy = self.board.find_corner_spawn(idx)
            g_data: Ghost = Ghost(Position(cx, cy), name, False, Direction.UP)
            result.append(
                GhostController(
                    g_data,
                    (cx, cy),
                    self.bfs,
                    self.tile_size,
                    self.speed,
                    speed_multiplier=self.difficulty.ghost_speed_mult,
                    ai_aggression=self.difficulty.ai_aggression,
                )
            )
        return result

    def start_new_game(self) -> None:
        """Reset game state metrics and build Level 1 with active tier."""
        self.level_specs = generate_level_progression(
            self.config, self.difficulty
        )
        self.level_max_time = self.difficulty.effective_level_time(
            self.config.level_max_time
        )
        self.game_state.score = 0
        self.game_state.lives = self.difficulty.effective_lives(
            self.config.lives
        )
        self.game_state.level = 1
        self.game_state.endless_mode = False
        self.game_state.score_multiplier = 1.0
        self.habit_tracker = PlayerHabitTracker()
        self.player.data.is_alive = True
        self.player.set_dash_cooldown(self.difficulty.dash_cooldown)
        self._sync_player_speed_multiplier()
        self.session_active = True
        self._time_accum = 0.0
        self._step_accum = 0.0
        self.load_level(1)

    def enter_endless_mode(self) -> None:
        """Continue seamlessly from Level 10 into scaling Endless Mode."""
        self.game_state.endless_mode = True
        self.game_state.status = "PLAY"
        self.session_active = True
        self.advance_level()

    def load_level(
        self,
        level_num: int,
        win_mode_override: Optional[str] = None,
        mission_override: Optional[str] = None,
    ) -> None:
        """Build maze, randomize win mode & mission, and reset positions."""
        self.bfs.clear_cache()
        self.habit_tracker.reset_level_spatial()
        spec = self._get_level_spec(level_num)
        self.win_mode = win_mode_override or pick_random_win_mode(level_num)
        pg_scale = 0.55 if self.win_mode == WinMode.KEYS_ESCAPE else 1.0
        self.board = self.make_board(level_num, pacgum_scale=pg_scale)

        self.keys_total = 3
        self.keys_collected = 0
        self.survival_timer = (
            self.difficulty.survival_duration
            if self.win_mode == WinMode.SURVIVE
            else 0.0
        )
        self.ultimate_overdrive = False

        if self.win_mode == WinMode.KEYS_ESCAPE:
            self.board.spawn_keys(self.keys_total)

        self.renderer.set_board(self.board)
        self.tile_size = self.renderer.tile_size
        self.speed = self._speed_for_tile(self.tile_size)
        self.player.tile_size = self.tile_size
        self.player.speed = self.speed
        self.player.set_dash_cooldown(self.difficulty.dash_cooldown)
        self.player.reset_level_abilities()
        self._sync_player_speed_multiplier()
        self.spawn_pos = self.board.find_spawn_position()
        self.ghosts = self.create_ghosts()
        self.reset_positions()
        self.game_state.time_left = self.level_max_time
        self._time_accum = 0.0
        self._step_accum = 0.0
        self._pacgum_cluster_target = None
        self._cluster_tick = 0
        self._prev_player_dir = Direction.NONE

        self.active_mission = mission_override or pick_side_mission(
            self.difficulty, self.win_mode
        )
        self.mission_completed = False
        self.mission_failed = False
        self.lives_lost_this_level = 0
        self._fright_window_eaten = 0

        self.zone_active = spec.is_zone_collapse
        self.zone_target_w = spec.zone_target_width
        self.zone_target_h = spec.zone_target_height
        self.super_spawn_timer = (
            self.difficulty.super_pacgum_spawn_interval
            if self.difficulty.super_pacgums_enabled
            else 0.0
        )
        self.shield_active = False
        self.grace_invuln_timer = 0.0
        self.freeze_timer = 0.0
        self.magnet_timer = 0.0
        self.powerup_spawn_timer = self.difficulty.powerup_spawn_interval
        if self.zone_active:
            self.zone_timer = self.difficulty.zone_interval
            self.zone_warning_window = min(
                3.5, max(1.5, self.difficulty.zone_interval * 0.38)
            )
            self.renderer.trigger_banner(
                f"LEVEL {level_num}: ZONE COLLAPSE!", Rgb.DANGER, 1.3
            )
        else:
            self.zone_timer = 0.0
            mode_label = {
                WinMode.COLLECT_PACGUMS: "COLLECT PACGUMS",
                WinMode.KEYS_ESCAPE: "KEYS & ESCAPE",
                WinMode.SURVIVE: f"SURVIVE {int(self.survival_timer)}s",
            }.get(self.win_mode, "COLLECT PACGUMS")
            self.renderer.trigger_banner(
                f"LEVEL {level_num}: {mode_label}", Rgb.CYAN, 1.1
            )

    def reset_positions(self) -> None:
        """Respawn player at center and ghosts at their home corners."""
        self.player.respawn(self.spawn_pos[0], self.spawn_pos[1])
        for ghost in self.ghosts:
            ghost.reset_to_spawn()

    def lose_life(self) -> bool:
        """Decrement lives unless invincible; return True on game loss."""
        if self.cheat.invinc_mode:
            return False
        self.game_state.lives -= 1
        self.lives_lost_this_level += 1
        if self.active_mission == MissionType.UNTOUCHABLE:
            self.mission_failed = True
        self.renderer.trigger_flash(Rgb.RED, 0.30)
        if self.game_state.lives <= 0:
            self.player.data.is_alive = False
            self.game_state.status = "LOSS"
            self.session_active = False
            return True
        self.renderer.trigger_banner("LIFE LOST!", Rgb.ORANGE, 0.9)
        return False

    def _speedrun_target_seconds(self) -> int:
        """Return remaining-seconds threshold for Speedrun mission."""
        return max(20, int(self.level_max_time * 0.42))

    def _ghost_hunter_target(self) -> int:
        """Return frightened-ghosts-eaten target for Ghost Hunter mission."""
        return 3 if self.difficulty.key == "sweaty" else 2

    def _award_mission_bonus(self) -> None:
        """Award mission bonus score and +10s time bonus."""
        if self.mission_completed or self.mission_failed:
            return
        self.mission_completed = True
        self.sound.play("mission")
        bonus = int(round(500 * self.game_state.score_multiplier))
        self.game_state.score += bonus
        self.game_state.time_left += 10
        self.renderer.add_popup(
            f"MISSION +{bonus}!",
            self.player.position.x,
            self.player.position.y,
            Rgb.SUCCESS,
            ttl=1.2,
        )
        self.renderer.trigger_banner("MISSION COMPLETE!", Rgb.SUCCESS, 0.9)

    def _complete_level(self) -> None:
        """Evaluate end-of-level side missions and advance progression."""
        if not self.mission_completed and not self.mission_failed:
            if (
                self.active_mission == MissionType.SPEEDRUN
                and self.game_state.time_left > self._speedrun_target_seconds()
            ):
                self._award_mission_bonus()
            elif (
                self.active_mission == MissionType.UNTOUCHABLE
                and self.lives_lost_this_level == 0
                and self.player.dashes_used == 0
            ):
                self._award_mission_bonus()
        self.advance_level()

    def advance_level(self) -> None:
        """Move to next level (or Endless) or trigger WIN at Level 10."""
        if (
            self.game_state.endless_mode
            or self.game_state.level < len(self.level_specs)
        ):
            self.game_state.level += 1
            if self.game_state.level > 10:
                self.game_state.score_multiplier = (
                    1.0 + 0.5 * (self.game_state.level - 10)
                )
            self.load_level(self.game_state.level)
        else:
            self.game_state.status = "WIN"
            self.session_active = False

    def _apply_cheat_action(self, action: str) -> None:
        """Execute a cheat quick-action triggered by hotkey or mouse click."""
        if action == CheatController.ACTION_SKIP_LEVEL:
            self.advance_level()
        elif action == CheatController.ACTION_ADD_SCORE:
            self.game_state.score += 500
            self.renderer.add_popup(
                "+500",
                self.player.position.x,
                self.player.position.y,
                Rgb.GOLD,
            )
        elif action == CheatController.ACTION_REFILL_TIME:
            self.game_state.time_left = self.level_max_time
            self._time_accum = 0.0
            self.renderer.trigger_banner("TIMER REFILLED", Rgb.PINK, 0.7)
        elif action == CheatController.ACTION_SPEED_BOOST:
            mult = self.cheat.speed_multiplier
            self._sync_player_speed_multiplier()
            if mult > 1.0:
                self.renderer.trigger_banner(
                    f"SPEED {mult:.1f}x", Rgb.CYAN, 0.65
                )

    def handle_event(self, event: Event) -> None:
        """Process movement, Dash, cheat hotkeys, and panel mouse input."""
        if event.type == pygame.KEYDOWN:
            controls = self.settings.controls
            dash_key = controls.get("dash", pygame.K_SPACE)
            is_dash = event.key == dash_key or (
                dash_key == pygame.K_SPACE
                and event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT)
            )
            if is_dash:
                if self.player.trigger_dash():
                    self.sound.play("dash")
                    if self.active_mission == MissionType.UNTOUCHABLE:
                        self.mission_failed = True
                    self.renderer.add_popup(
                        "DASH!",
                        self.player.position.x,
                        self.player.position.y,
                        Rgb.CYAN,
                        ttl=0.6,
                    )
                return
            self.player.handle_key(event.key, controls=controls)
            action = self.cheat.handle_key_action(
                event.key,
                toggle_key=controls.get("cheat_toggle", pygame.K_c),
                hide_key=controls.get("cheat_hide", pygame.K_h),
            )
            self._apply_cheat_action(action)
        elif event.type == pygame.MOUSEMOTION:
            self.cheat.handle_mouse_motion(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            _, action = self.cheat.handle_mouse_click(event.pos)
            self._apply_cheat_action(action)

    def check_collisions(self) -> None:
        """Handle overlaps between player and ghosts."""
        thresh_sq: float = (self.tile_size * 0.7) ** 2
        px, py = self.player.position.x, self.player.position.y
        for ghost in self.ghosts:
            if ghost.is_eaten:
                continue
            dx: float = self.player.pixel_x - ghost.pixel_x
            dy: float = self.player.pixel_y - ghost.pixel_y
            same_tile: bool = (
                ghost.position.x == px and ghost.position.y == py
            )
            if dx * dx + dy * dy <= thresh_sq or same_tile:
                if ghost.data.is_edible:
                    ghost.make_eaten()
                    self.sound.play("eat")
                    pts = int(
                        round(
                            self.config.points_per_ghost
                            * self.game_state.score_multiplier
                        )
                    )
                    self.game_state.score += pts
                    self._fright_window_eaten += 1
                    if (
                        self.active_mission == MissionType.GHOST_HUNTER
                        and self._fright_window_eaten
                        >= self._ghost_hunter_target()
                    ):
                        self._award_mission_bonus()
                    self.renderer.add_popup(
                        f"+{pts}", ghost.position.x, ghost.position.y, Rgb.CYAN
                    )
                    self.renderer.trigger_flash(Rgb.CYAN, 0.18)
                elif (
                    not self.cheat.invinc_mode
                    and self.grace_invuln_timer <= 0.0
                ):
                    if self.shield_active:
                        self.shield_active = False
                        self.grace_invuln_timer = 1.5
                        self.sound.play("shield_break")
                        self.renderer.trigger_flash(Rgb.CYAN, 0.28)
                        self.renderer.trigger_banner(
                            "SHIELD SHATTERED!", Rgb.CYAN, 0.9
                        )
                        self.renderer.add_popup(
                            "SHIELD!", px, py, Rgb.CYAN, ttl=0.9
                        )
                        for near_g in self.ghosts:
                            if near_g.is_eaten:
                                continue
                            dist = abs(near_g.position.x - px) + abs(
                                near_g.position.y - py
                            )
                            if dist <= 3:
                                near_g.current_direction = (
                                    Direction.OPPOSITES.get(
                                        near_g.current_direction,
                                        Direction.NONE,
                                    )
                                )
                        break
                    self.sound.play("hit")
                    if not self.lose_life():
                        self.reset_positions()
                    break

    def _build_ghost_penalties(
        self,
        current_ghost: GhostController,
        player_pos: Tuple[int, int],
    ) -> Dict[Tuple[int, int], float]:
        """Build dynamic congestion penalties from sibling trajectories."""
        penalties: Dict[Tuple[int, int], float] = {}
        for sib in self.ghosts:
            if sib is current_ghost or sib.is_eaten:
                continue
            sx, sy = sib.position.x, sib.position.y
            penalties[(sx, sy)] = penalties.get((sx, sy), 0.0) + 6.0
            dx, dy = Direction.VECTORS[sib.current_direction]
            if dx != 0 or dy != 0:
                ahead1 = (sx + dx, sy + dy)
                ahead2 = (sx + 2 * dx, sy + 2 * dy)
                penalties[ahead1] = penalties.get(ahead1, 0.0) + 3.5
                penalties[ahead2] = penalties.get(ahead2, 0.0) + 2.0
            for idx, step_pos in enumerate(sib.claimed_path[:5]):
                weight = max(1.0, 2.8 - idx * 0.4)
                penalties[step_pos] = penalties.get(step_pos, 0.0) + weight
        penalties.pop(player_pos, None)
        return penalties

    def _spawn_escape_door(self) -> None:
        """Spawn Escape Door at farthest/most contested tile & overdrive."""
        px, py = self.player.position.x, self.player.position.y
        p_dist = self.bfs.get_distance_map(self.board, px, py)
        g_dists = [
            self.bfs.get_distance_map(
                self.board, g.position.x, g.position.y
            )
            for g in self.ghosts
        ]
        candidates = [
            pos
            for pos in self.board.reachable
            if pos != (px, py)
            and self.board.is_in_safe_zone(pos[0], pos[1])
            and not self.board.is_wall(pos[0], pos[1])
            and self.board.has_valid_exit(pos[0], pos[1])
        ]
        if not candidates:
            return
        best = max(
            candidates,
            key=lambda pos: (
                p_dist.get(pos, 0)
                - 0.30 * min(gd.get(pos, 30) for gd in g_dists)
            ),
        )
        if self.board.place_escape_door(best[0], best[1]):
            self.renderer.erase_pacgum(best[0], best[1])
            self.ultimate_overdrive = True
            for ghost in self.ghosts:
                ghost.ultimate_overdrive = True
                ghost._sync_effective_speed()
            self.renderer.trigger_flash(Rgb.SUCCESS, 0.30)
            self.renderer.trigger_banner(
                "ESCAPE DOOR OPEN! OVERDRIVE!", Rgb.SUCCESS, 1.3
            )

    def trigger_zone_collapse_wave(self) -> bool:
        """Collapse one perimeter ring in Level 10 and reconcile entities."""
        if not self.board.can_collapse_zone(
            self.zone_target_w, self.zone_target_h
        ):
            return True

        px, py = self.player.position.x, self.player.position.y
        protected: Set[Tuple[int, int]] = {(px, py)} | {
            (g.position.x, g.position.y) for g in self.ghosts
        }
        collapsed = self.board.collapse_zone_ring(
            self.zone_target_w,
            self.zone_target_h,
            protected_positions=protected,
        )
        if not collapsed:
            return True

        self.bfs.clear_cache()
        self.renderer.refresh_zone_surfaces()
        self.spawn_pos = self.board.spawn_pos
        self._pacgum_cluster_target = None

        for ghost in self.ghosts:
            if (
                not self.board.is_in_safe_zone(ghost.spawn_x, ghost.spawn_y)
                or (ghost.spawn_x, ghost.spawn_y) not in self.board.reachable
                or not self.board.has_valid_exit(
                    ghost.spawn_x, ghost.spawn_y
                )
            ):
                ghost.spawn_x, ghost.spawn_y = (
                    self.board.find_nearest_safe_open(
                        ghost.spawn_x, ghost.spawn_y
                    )
                )
            gx, gy = ghost.position.x, ghost.position.y
            if (
                (gx, gy) in collapsed
                or not self.board.is_in_safe_zone(gx, gy)
                or self.board.is_wall(gx, gy)
                or (gx, gy) not in self.board.reachable
                or not self.board.has_valid_exit(gx, gy)
            ):
                ngx, ngy = self.board.find_nearest_safe_open(gx, gy)
                ghost.set_grid_pos(ngx, ngy)
                ghost._last_decision_tile = None
                ghost.claimed_path.clear()

        on_storm = (
            (px, py) in collapsed
            or not self.board.is_in_safe_zone(px, py)
        )
        trapped_player = (
            on_storm
            or self.board.is_wall(px, py)
            or (px, py) not in self.board.reachable
            or not self.board.has_valid_exit(px, py)
        )
        if trapped_player:
            npx, npy = self.board.find_nearest_safe_open(px, py)
            self.player.set_grid_pos(npx, npy)
            if (
                on_storm
                and self.difficulty.storm_lethal
                and not self.cheat.invinc_mode
            ):
                if self.lose_life():
                    return False
                self.renderer.trigger_banner(
                    "STORM HIT! -1 LIFE", Rgb.DANGER, 1.0
                )
            else:
                self.renderer.trigger_flash(Rgb.ORANGE, 0.25)
                self.renderer.trigger_banner(
                    "ZONE COLLAPSED!", Rgb.ORANGE, 0.9
                )
        else:
            self.renderer.trigger_flash(Rgb.ORANGE, 0.20)
            self.renderer.trigger_banner("ZONE SHRUNK!", Rgb.ORANGE, 0.8)

        if (
            self.board.last_engulfed_supers > 0
            and self.difficulty.super_pacgums_enabled
        ):
            if self.difficulty.super_pacgum_relocate_on_zone:
                if len(self.board.super_pacgums) == 0:
                    if not self.spawn_super_pacgum_batch(announce=False):
                        self.super_spawn_timer = 0.25
            elif len(self.board.super_pacgums) == 0:
                self.super_spawn_timer = (
                    self.difficulty.super_pacgum_spawn_interval
                )

        if (
            self.win_mode == WinMode.COLLECT_PACGUMS
            and self.board.remaining_pacgums <= 0
        ):
            self._complete_level()
            return self.game_state.status == "PLAY"
        return True

    def spawn_super_pacgum_batch(self, announce: bool = True) -> bool:
        """Spawn up to 4 well-separated Super-Pacgums in BFS band."""
        if (
            not self.difficulty.super_pacgums_enabled
            or len(self.board.super_pacgums) > 0
        ):
            return False

        px, py = self.player.position.x, self.player.position.y
        dist_map = self.bfs.get_distance_map(self.board, px, py)
        safe_dists = [
            d
            for pos, d in dist_map.items()
            if self.board.is_in_safe_zone(pos[0], pos[1])
        ]
        max_dist = max(safe_dists, default=0)

        candidates: List[Tuple[Tuple[int, int], int]] = [
            (pos, dist)
            for pos, dist in dist_map.items()
            if pos != (px, py)
            and self.board.is_in_safe_zone(pos[0], pos[1])
            and not self.board.is_wall(pos[0], pos[1])
            and self.board.has_valid_exit(pos[0], pos[1])
            and self.board.grid[pos[1]][pos[0]] == TileType.EMPTY
        ]
        if not candidates:
            return False

        min_d = self.difficulty.super_pacgum_min_dist_ratio * max_dist
        max_d = self.difficulty.super_pacgum_max_dist_ratio * max_dist
        in_band = [pos for pos, d in candidates if min_d <= d <= max_d]
        pool = in_band if in_band else [pos for pos, _ in candidates]

        target_count = max(1, self.difficulty.super_pacgum_count)
        chosen_list: List[Tuple[int, int]] = [random.choice(pool)]
        remaining = [p for p in pool if p != chosen_list[0]]
        if len(remaining) < target_count - 1:
            extra = [
                pos
                for pos, _ in candidates
                if pos != chosen_list[0] and pos not in remaining
            ]
            remaining.extend(extra)

        while len(chosen_list) < target_count and remaining:
            best = max(
                remaining,
                key=lambda c: min(
                    abs(c[0] - p[0]) + abs(c[1] - p[1]) for p in chosen_list
                ),
            )
            chosen_list.append(best)
            remaining.remove(best)

        placed = 0
        for cx, cy in chosen_list:
            if self.board.place_super_pacgum(cx, cy):
                placed += 1
        if placed <= 0:
            return False
        if announce:
            label = f"POWER x{placed}!" if placed > 1 else "POWER!"
            self.renderer.add_popup(
                label, chosen_list[0][0], chosen_list[0][1], Rgb.GOLD, ttl=1.1
            )
        return True

    def spawn_super_pacgum(self, announce: bool = True) -> bool:
        """Spawn a batch of Super-Pacgums (legacy alias)."""
        return self.spawn_super_pacgum_batch(announce=announce)

    def _step_super_pacgum_spawn(self, dt: float) -> None:
        """Count down cooldown and spawn batch when 0 Super-Pacgums remain."""
        if not self.difficulty.super_pacgums_enabled:
            return
        if len(self.board.super_pacgums) > 0:
            return
        self.super_spawn_timer -= dt
        if self.super_spawn_timer <= 0.0:
            if self.spawn_super_pacgum_batch(announce=True):
                self.super_spawn_timer = 0.0
            else:
                self.super_spawn_timer = 0.25

    def spawn_random_powerup(self) -> bool:
        """Spawn one rare bonus power-up orb (Shield, Freeze, or Magnet)."""
        if len(self.board.powerups) > 0:
            return False
        px, py = self.player.position.x, self.player.position.y
        candidates = [
            pos
            for pos in self.board.reachable
            if pos != (px, py)
            and self.board.is_in_safe_zone(pos[0], pos[1])
            and not self.board.is_wall(pos[0], pos[1])
            and self.board.has_valid_exit(pos[0], pos[1])
            and self.board.grid[pos[1]][pos[0]] == TileType.EMPTY
        ]
        if not candidates:
            return False
        pos = random.choice(candidates)
        choices = [TileType.POWER_FREEZE, TileType.POWER_MAGNET]
        if not self.shield_active:
            choices.append(TileType.POWER_SHIELD)
        p_type = random.choice(choices)
        if not self.board.place_powerup(pos[0], pos[1], p_type):
            return False
        self.renderer.add_popup(
            "BONUS ORB!", pos[0], pos[1], Rgb.CYAN, ttl=0.9
        )
        return True

    def _step_powerup_spawn(self, dt: float) -> None:
        """Count down cooldown and spawn periodic bonus power-up."""
        if len(self.board.powerups) > 0:
            return
        self.powerup_spawn_timer -= dt
        if self.powerup_spawn_timer <= 0.0:
            if self.spawn_random_powerup():
                self.powerup_spawn_timer = (
                    self.difficulty.powerup_spawn_interval
                )
            else:
                self.powerup_spawn_timer = 1.0

    def _apply_magnet(self) -> None:
        """Pull regular pacgums within 3-tile Manhattan radius of Pac-Man."""
        px, py = self.player.position.x, self.player.position.y
        pts_each = int(
            round(
                self.config.points_per_pacgum
                * self.game_state.score_multiplier
            )
        )
        for dy in range(-3, 4):
            ny = py + dy
            if not (0 <= ny < self.board.height):
                continue
            for dx in range(-3, 4):
                if abs(dx) + abs(dy) > 3:
                    continue
                nx = px + dx
                if not (0 <= nx < self.board.width):
                    continue
                if self.board.grid[ny][nx] == TileType.PACGUM:
                    self.board.grid[ny][nx] = TileType.EMPTY
                    self.board.remaining_pacgums = max(
                        0, self.board.remaining_pacgums - 1
                    )
                    self.renderer.erase_pacgum(nx, ny)
                    self.game_state.score += pts_each
                    if self.win_mode == WinMode.SURVIVE:
                        self.survival_timer = max(
                            0.0, self.survival_timer - 0.5
                        )

    def _step_zone_collapse(self, dt: float) -> bool:
        """Advance Level 10 zone timer and trigger collapse waves."""
        if not self.zone_active:
            return True
        if not self.board.can_collapse_zone(
            self.zone_target_w, self.zone_target_h
        ):
            self.zone_timer = 0.0
            return True
        self.zone_timer -= dt
        while self.zone_timer <= 0.0 and self.board.can_collapse_zone(
            self.zone_target_w, self.zone_target_h
        ):
            self.zone_timer += max(0.5, self.difficulty.zone_interval)
            if not self.trigger_zone_collapse_wave():
                return False
        return True

    def _update_habit_tracker(self) -> None:
        """Record Pac-Man turns, warp escapes, and dash jukes."""
        px, py = self.player.position.x, self.player.position.y
        cur_dir = self.player.current_direction
        if cur_dir != self._prev_player_dir and cur_dir != Direction.NONE:
            exits = sum(
                1 for d in CARDINAL if self.board.can_move(px, py, d)
            )
            if exits >= 3:
                self.habit_tracker.record_turn(cur_dir)
            self._prev_player_dir = cur_dir

        if self.player.just_warped:
            self.player.just_warped = False
            self.habit_tracker.record_escape((px, py), used_tunnel=True)
        elif self.player.dash_active_timer > 0.0:
            near_ghost = any(
                not g.is_eaten
                and abs(g.position.x - px) + abs(g.position.y - py) <= 5
                for g in self.ghosts
            )
            if near_ghost:
                self.habit_tracker.record_escape((px, py), used_dash=True)

    def _step_simulation(self) -> bool:
        """Advance one fixed 60 Hz logic tick; return False if play ended."""
        self.grace_invuln_timer = max(
            0.0, self.grace_invuln_timer - self.FIXED_STEP
        )
        self.freeze_timer = max(0.0, self.freeze_timer - self.FIXED_STEP)
        self.magnet_timer = max(0.0, self.magnet_timer - self.FIXED_STEP)

        eaten: Optional[int] = self.player.update(
            self.board, self.game_state, self.FIXED_STEP
        )
        self._update_habit_tracker()

        if eaten == TileType.PACGUM:
            self.sound.play("eat")
            self.renderer.erase_pacgum(
                self.player.position.x, self.player.position.y
            )
            self._pacgum_cluster_target = None
            if self.win_mode == WinMode.SURVIVE:
                self.survival_timer = max(0.0, self.survival_timer - 0.5)
                self.player.dash_cooldown_timer = max(
                    0.0, self.player.dash_cooldown_timer - 0.5
                )
        elif eaten == TileType.SUPER_PACGUM:
            self.sound.play("power")
            self.board.clear_super_pacgums()
            self._pacgum_cluster_target = None
            self._fright_window_eaten = 0
            self.super_spawn_timer = (
                self.difficulty.super_pacgum_spawn_interval
                if self.difficulty.super_pacgums_enabled
                else 0.0
            )
            self.renderer.add_popup(
                f"+{self.config.points_per_super_pacgum}",
                self.player.position.x,
                self.player.position.y,
                Rgb.GOLD,
            )
            self.renderer.trigger_flash(Rgb.GOLD, 0.25)
            fright_frames = self.difficulty.frightened_frames(60)
            if fright_frames > 0:
                self.renderer.trigger_banner("POWER UP!", Rgb.GOLD, 0.75)
                for ghost in self.ghosts:
                    ghost.set_frightened(fright_frames)
        elif eaten == TileType.POWER_SHIELD:
            self.shield_active = True
            self.sound.play("shield")
            self.renderer.trigger_banner("SHIELD ACTIVE!", Rgb.CYAN, 0.9)
            self.renderer.add_popup(
                "SHIELD!",
                self.player.position.x,
                self.player.position.y,
                Rgb.CYAN,
            )
        elif eaten == TileType.POWER_FREEZE:
            self.freeze_timer = 4.0
            self.sound.play("freeze")
            self.renderer.trigger_banner("GHOSTS FROZEN 4s!", Rgb.CYAN, 0.9)
            self.renderer.add_popup(
                "FREEZE!",
                self.player.position.x,
                self.player.position.y,
                Rgb.CYAN,
            )
        elif eaten == TileType.POWER_MAGNET:
            self.magnet_timer = 6.0
            self.sound.play("magnet")
            self.renderer.trigger_banner("MAGNET ACTIVE 6s!", Rgb.PINK, 0.9)
            self.renderer.add_popup(
                "MAGNET!",
                self.player.position.x,
                self.player.position.y,
                Rgb.PINK,
            )
        elif eaten == TileType.KEY:
            self.sound.play("key")
            self.keys_collected += 1
            self.renderer.add_popup(
                f"KEY {self.keys_collected}/{self.keys_total}",
                self.player.position.x,
                self.player.position.y,
                Rgb.GOLD,
                ttl=1.0,
            )
            self.renderer.trigger_flash(Rgb.GOLD, 0.20)
            if (
                self.keys_collected >= self.keys_total
                and self.board.escape_door is None
            ):
                self._spawn_escape_door()
        elif eaten == TileType.ESCAPE_DOOR:
            self.sound.play("door")
            self._complete_level()
            return self.game_state.status == "PLAY"

        if self.magnet_timer > 0.0:
            self._apply_magnet()

        p_pos: Tuple[int, int] = (
            self.player.position.x,
            self.player.position.y,
        )
        self._cluster_tick += 1
        if (
            self._pacgum_cluster_target is None
            or self._cluster_tick % 30 == 0
        ):
            self._pacgum_cluster_target = (
                GhostController.find_dense_pacgum_target(self.board, p_pos)
            )

        blinky_pos: Tuple[int, int] = (
            self.ghosts[0].position.x,
            self.ghosts[0].position.y,
        )
        for ghost in self.ghosts:
            ghost.update_elroy_state(
                self.board.remaining_pacgums,
                self.board.initial_pacgums,
                self.difficulty.elroy_speed_boost,
            )
            if self.freeze_timer > 0.0 and not ghost.is_eaten:
                continue
            occupied: Set[Tuple[int, int]] = {
                (g.position.x, g.position.y)
                for g in self.ghosts
                if g is not ghost and not g.is_eaten
            }
            occupied.discard(p_pos)
            penalties = self._build_ghost_penalties(ghost, p_pos)
            ghost.update(
                self.board,
                p_pos[0],
                p_pos[1],
                self.player.current_direction,
                blinky_pos,
                occupied,
                penalties=penalties,
                pacgum_target=self._pacgum_cluster_target,
                habit_tracker=self.habit_tracker,
                dt=self.FIXED_STEP,
            )

        self.check_collisions()
        if self.game_state.status != "PLAY":
            return False

        if (
            self.win_mode == WinMode.COLLECT_PACGUMS
            and self.board.remaining_pacgums <= 0
        ):
            self._complete_level()
            return self.game_state.status == "PLAY"
        if self.win_mode == WinMode.SURVIVE and self.survival_timer <= 0.0:
            self._complete_level()
            return self.game_state.status == "PLAY"
        return True

    def max_frightened_seconds(self) -> int:
        """Return remaining frightened power-up seconds (0 if inactive)."""
        max_frames = max(
            (g.frightened_timer for g in self.ghosts if g.data.is_edible),
            default=0,
        )
        return (max_frames + 59) // 60 if max_frames > 0 else 0

    def power_ready_ratio(self) -> float:
        """Return 0.0..1.0 remaining ratio for active Super-Pacgum power."""
        total_frames = self.difficulty.frightened_frames(60)
        if total_frames <= 0:
            return 0.0
        max_frames = max(
            (g.frightened_timer for g in self.ghosts if g.data.is_edible),
            default=0,
        )
        return max(0.0, min(1.0, max_frames / float(total_frames)))

    def is_zone_warning(self) -> bool:
        """Return True when Level 10 outer ring is about to collapse."""
        return (
            self.zone_active
            and self.board.can_collapse_zone(
                self.zone_target_w, self.zone_target_h
            )
            and self.zone_timer <= self.zone_warning_window
        )

    def zone_seconds_left(self) -> Optional[int]:
        """Return countdown seconds to next Level 10 zone collapse."""
        if not self.zone_active:
            return None
        if not self.board.can_collapse_zone(
            self.zone_target_w, self.zone_target_h
        ):
            return 0
        return max(0, int(math.ceil(self.zone_timer)))

    def dash_ready_ratio(self) -> float:
        """Return 0.0..1.0 fill ratio for HUD Dash cooldown bar."""
        if self.player.dash_active_timer > 0.0:
            return 1.0
        if self.player.dash_cooldown_timer <= 0.0:
            return 1.0
        return max(
            0.0,
            1.0
            - (
                self.player.dash_cooldown_timer
                / max(0.1, self.player.dash_cooldown_max)
            ),
        )

    def hud_mode_text(self) -> str:
        """Return concise win-mode status string for HUD."""
        if self.win_mode == WinMode.KEYS_ESCAPE:
            if self.board.escape_door is not None:
                return "MODE: REACH ESCAPE DOOR!"
            return (
                f"MODE: KEYS {self.keys_collected}/{self.keys_total}"
            )
        if self.win_mode == WinMode.SURVIVE:
            sec = max(0, int(math.ceil(self.survival_timer)))
            return f"MODE: SURVIVE {sec}s"
        return f"MODE: DOTS ({self.board.remaining_pacgums} LEFT)"

    def hud_mission_status(self) -> Tuple[str, Tuple[int, int, int]]:
        """Return (label, color) for active Side Mission in HUD."""
        if self.mission_completed:
            return "MISSION: COMPLETE (+500)", Rgb.SUCCESS
        if self.mission_failed:
            return "MISSION: FAILED", Rgb.DANGER
        if self.active_mission == MissionType.SPEEDRUN:
            tgt = self._speedrun_target_seconds()
            return f"MISSION: SPEEDRUN (>{tgt}s left)", Rgb.GOLD
        if self.active_mission == MissionType.GHOST_HUNTER:
            tgt = self._ghost_hunter_target()
            return (
                f"MISSION: HUNTER ({self._fright_window_eaten}/{tgt})",
                Rgb.CYAN,
            )
        return "MISSION: UNTOUCHABLE (No Hit/Dash)", Rgb.PINK

    def render_only(self) -> None:
        """Render current playfield without advancing simulation."""
        self.renderer.render_all(
            self.player,
            self.ghosts,
            invincible=(
                self.cheat.invinc_mode or self.grace_invuln_timer > 0.0
            ),
            zone_warning=self.is_zone_warning(),
            zone_target_w=self.zone_target_w,
            zone_target_h=self.zone_target_h,
            shield_active=self.shield_active,
            ghosts_frozen=self.freeze_timer > 0.0,
            show_ai_paths=self.cheat.show_ai_paths,
            low_spec=self.settings.is_low_spec,
            screen_fx=self.settings.screen_fx,
        )
        self.cheat.render(self.screen)

    def update_and_render(self, dt: float = FIXED_STEP) -> None:
        """Update timers, entities, collisions, and draw frame."""
        if not self.session_active:
            self.start_new_game()

        clamped_dt = max(0.0, min(dt, 0.1))
        self.habit_tracker.decay_tick(clamped_dt)
        self._time_accum += clamped_dt
        while self._time_accum >= 1.0:
            self._time_accum -= 1.0
            self.game_state.time_left -= 1
            if self.game_state.time_left <= 0:
                if self.lose_life():
                    return
                self.game_state.time_left = self.level_max_time
                self.reset_positions()

        if self.win_mode == WinMode.SURVIVE and self.survival_timer > 0.0:
            self.survival_timer = max(0.0, self.survival_timer - clamped_dt)

        if not self._step_zone_collapse(clamped_dt):
            return
        self._step_super_pacgum_spawn(clamped_dt)
        self._step_powerup_spawn(clamped_dt)

        if 0.011 <= clamped_dt <= 0.024:
            steps = 1
            self._step_accum = 0.0
        else:
            self._step_accum += clamped_dt
            steps = 0
            while self._step_accum >= self.FIXED_STEP and steps < 3:
                self._step_accum -= self.FIXED_STEP
                steps += 1

        for _ in range(steps):
            if not self._step_simulation():
                return

        self.renderer.update_effects(clamped_dt)
        self.render_only()
