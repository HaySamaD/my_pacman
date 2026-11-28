"""Unified gameplay facade connecting Core UI with Maze, Entities, AI."""

import random
from typing import List, Optional, Set, Tuple

import pygame
from pygame.event import Event

from ...d1_helpers import Rgb
from ...d2_classes import (
    Config,
    Direction,
    GameState,
    Ghost,
    Player,
    Position,
    TileType,
)
from .m1_maze_board import MazeBoard
from .m2_bfs import Bfs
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
    ) -> None:
        """Initialize gameplay subsystems and load initial level."""
        self.screen: pygame.Surface = screen
        self.config: Config = config
        self.game_state: GameState = game_state
        self.game_state.lives = config.lives
        self.game_state.time_left = config.level_max_time
        self.tile_size: int = 40
        self.speed: int = 2
        self.session_active: bool = True
        self._time_accum: float = 0.0
        self._step_accum: float = 0.0

        self.bfs: Bfs = Bfs()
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
        self.ghosts: List[GhostController] = self.create_ghosts()

    def _speed_for_tile(self, tile_size: int) -> int:
        """Choose smooth integer pixel speed compatible with tile_size."""
        return 2 if tile_size >= 24 else 1

    def on_resize(self, screen: pygame.Surface) -> None:
        """Reflow playfield and entity pixel coordinates without resetting."""
        self.screen = screen
        self.renderer.on_resize(screen)
        new_ts = self.renderer.tile_size
        new_speed = self._speed_for_tile(new_ts)
        self.tile_size = new_ts
        self.speed = new_speed
        self.player.rescale_tile_size(new_ts, new_speed)
        self.player.speed_multiplier = self.cheat.speed_multiplier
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

    def make_board(self, level_num: int) -> MazeBoard:
        """Build a MazeBoard for the given 1-based level number."""
        idx = max(0, min(len(self.config.levels_data) - 1, level_num - 1))
        lvl = self.config.levels_data[idx]
        seed: int = (
            self.config.seed
            if level_num == 1
            else random.randint(1000, 999999)
        )
        return MazeBoard(lvl.width, lvl.height, seed, lvl.pacgum)

    def create_ghosts(self) -> List[GhostController]:
        """Instantiate the 4 arcade ghosts in their respective corners."""
        names: Tuple[str, ...] = ("blinky", "pinky", "inky", "clyde")
        result: List[GhostController] = []
        for idx, name in enumerate(names):
            cx, cy = self.board.find_corner_spawn(idx)
            g_data: Ghost = Ghost(Position(cx, cy), name, False, Direction.UP)
            result.append(
                GhostController(
                    g_data, (cx, cy), self.bfs, self.tile_size, self.speed
                )
            )
        return result

    def start_new_game(self) -> None:
        """Reset game state metrics and build Level 1 with fixed seed."""
        self.game_state.score = 0
        self.game_state.lives = self.config.lives
        self.game_state.level = 1
        self.player.data.is_alive = True
        self.player.speed_multiplier = self.cheat.speed_multiplier
        self.session_active = True
        self._time_accum = 0.0
        self._step_accum = 0.0
        self.load_level(1)

    def load_level(self, level_num: int) -> None:
        """Build maze for specified level index and reset positions."""
        self.bfs.clear_cache()
        self.board = self.make_board(level_num)
        self.renderer.set_board(self.board)
        self.tile_size = self.renderer.tile_size
        self.speed = self._speed_for_tile(self.tile_size)
        self.player.tile_size = self.tile_size
        self.player.speed = self.speed
        self.player.speed_multiplier = self.cheat.speed_multiplier
        self.spawn_pos = self.board.find_spawn_position()
        self.ghosts = self.create_ghosts()
        self.reset_positions()
        self.game_state.time_left = self.config.level_max_time
        self._time_accum = 0.0
        self._step_accum = 0.0
        self.renderer.trigger_banner(f"LEVEL {level_num}", Rgb.CYAN, 0.9)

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
        self.renderer.trigger_flash(Rgb.RED, 0.30)
        if self.game_state.lives <= 0:
            self.player.data.is_alive = False
            self.game_state.status = "LOSS"
            self.session_active = False
            return True
        self.renderer.trigger_banner("LIFE LOST!", Rgb.ORANGE, 0.9)
        return False

    def advance_level(self) -> None:
        """Move to next level or trigger WIN status if all completed."""
        if self.game_state.level < len(self.config.levels_data):
            self.game_state.level += 1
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
            self.game_state.time_left = self.config.level_max_time
            self._time_accum = 0.0
            self.renderer.trigger_banner("TIMER REFILLED", Rgb.PINK, 0.7)
        elif action == CheatController.ACTION_SPEED_BOOST:
            mult = self.cheat.speed_multiplier
            self.player.speed_multiplier = mult
            if mult > 1.0:
                self.renderer.trigger_banner(
                    f"SPEED {mult:.1f}x", Rgb.CYAN, 0.65
                )

    def handle_event(self, event: Event) -> None:
        """Process player movement, cheat hotkeys, and panel mouse input."""
        if event.type == pygame.KEYDOWN:
            self.player.handle_key(event.key)
            action = self.cheat.handle_key_action(event.key)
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
                    pts = self.config.points_per_ghost
                    self.game_state.score += pts
                    self.renderer.add_popup(
                        f"+{pts}", ghost.position.x, ghost.position.y, Rgb.CYAN
                    )
                    self.renderer.trigger_flash(Rgb.CYAN, 0.18)
                elif not self.cheat.invinc_mode:
                    if not self.lose_life():
                        self.reset_positions()
                    break

    def _step_simulation(self) -> bool:
        """Advance one fixed 60 Hz logic tick; return False if play ended."""
        eaten: Optional[int] = self.player.update(
            self.board, self.game_state
        )
        if eaten == TileType.PACGUM:
            self.renderer.erase_pacgum(
                self.player.position.x, self.player.position.y
            )
        elif eaten == TileType.SUPER_PACGUM:
            self.renderer.add_popup(
                f"+{self.config.points_per_super_pacgum}",
                self.player.position.x,
                self.player.position.y,
                Rgb.GOLD,
            )
            self.renderer.trigger_flash(Rgb.GOLD, 0.25)
            self.renderer.trigger_banner("POWER UP!", Rgb.GOLD, 0.75)
            for ghost in self.ghosts:
                ghost.set_frightened(420)

        p_pos: Tuple[int, int] = (
            self.player.position.x,
            self.player.position.y,
        )
        blinky_pos: Tuple[int, int] = (
            self.ghosts[0].position.x,
            self.ghosts[0].position.y,
        )
        for ghost in self.ghosts:
            occupied: Set[Tuple[int, int]] = {
                (g.position.x, g.position.y)
                for g in self.ghosts
                if g is not ghost and not g.is_eaten
            }
            occupied.discard(p_pos)
            ghost.update(
                self.board,
                p_pos[0],
                p_pos[1],
                self.player.current_direction,
                blinky_pos,
                occupied,
            )

        self.check_collisions()
        if self.game_state.status != "PLAY":
            return False
        if self.board.remaining_pacgums <= 0:
            self.advance_level()
            if self.game_state.status != "PLAY":
                return False
        return True

    def max_frightened_seconds(self) -> int:
        """Return remaining frightened power-up seconds (0 if inactive)."""
        max_frames = max(
            (g.frightened_timer for g in self.ghosts if g.data.is_edible),
            default=0,
        )
        return (max_frames + 59) // 60 if max_frames > 0 else 0

    def render_only(self) -> None:
        """Render current playfield without advancing simulation."""
        self.renderer.render_all(
            self.player, self.ghosts, invincible=self.cheat.invinc_mode
        )
        self.cheat.render(self.screen)

    def update_and_render(self, dt: float = FIXED_STEP) -> None:
        """Update timers, entities, collisions, and draw frame."""
        if not self.session_active:
            self.start_new_game()

        clamped_dt = max(0.0, min(dt, 0.1))
        self._time_accum += clamped_dt
        while self._time_accum >= 1.0:
            self._time_accum -= 1.0
            self.game_state.time_left -= 1
            if self.game_state.time_left <= 0:
                if self.lose_life():
                    return
                self.game_state.time_left = self.config.level_max_time
                self.reset_positions()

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
