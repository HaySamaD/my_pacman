"""Player controller with smooth rotation, cornering buffer, and Dash."""

from typing import Dict, List, Optional, Tuple

import pygame

from ...d2_classes import Config, Direction, GameState, Player, TileType
from .m1_maze_board import MazeBoard
from .m3_movement import MovementController


class PlayerController(MovementController):
    """Controls Pac-Man movement, angular interpolation, Dash, and items."""

    DASH_DURATION: float = 0.50
    DASH_SPEED_MULT: float = 1.85
    INPUT_BUFFER_WINDOW: float = 0.12
    TURN_SPEED_DEG: float = 900.0

    DIR_ANGLES: Dict[str, float] = {
        Direction.RIGHT: 0.0,
        Direction.UP: 90.0,
        Direction.LEFT: 180.0,
        Direction.DOWN: 270.0,
    }

    KEY_MAP: Dict[int, str] = {
        pygame.K_UP: Direction.UP,
        pygame.K_w: Direction.UP,
        pygame.K_DOWN: Direction.DOWN,
        pygame.K_s: Direction.DOWN,
        pygame.K_LEFT: Direction.LEFT,
        pygame.K_a: Direction.LEFT,
        pygame.K_RIGHT: Direction.RIGHT,
        pygame.K_d: Direction.RIGHT,
    }

    def __init__(
        self,
        player_data: Player,
        config: Config,
        tile_size: int = 40,
        speed: int = 2,
    ) -> None:
        """Initialize player controller, rotation angle, and Dash state."""
        super().__init__(
            player_data.position, player_data.direction, tile_size, speed
        )
        self.data: Player = player_data
        self.corner_tolerance_ratio = 0.38
        self.visual_angle: float = self.DIR_ANGLES.get(
            player_data.direction, 0.0
        )
        self._target_angle: float = self.visual_angle
        self.base_speed_multiplier: float = 1.0
        self.dash_active_timer: float = 0.0
        self.dash_cooldown_timer: float = 0.0
        self.dash_cooldown_max: float = 5.0
        self.dashes_used: int = 0
        self.dash_trail: List[Tuple[float, float, float]] = []
        self._buffer_dir: str = Direction.NONE
        self._buffer_timer: float = 0.0
        self.points: Dict[int, int] = {
            TileType.PACGUM: config.points_per_pacgum,
            TileType.SUPER_PACGUM: config.points_per_super_pacgum,
            TileType.KEY: 150,
        }

    def set_dash_cooldown(self, cooldown_sec: float) -> None:
        """Configure difficulty-scaled Dash cooldown."""
        self.dash_cooldown_max = max(1.0, cooldown_sec)

    def reset_level_abilities(self) -> None:
        """Reset Dash timers, trail, and input buffer for a new level."""
        self.dash_active_timer = 0.0
        self.dash_cooldown_timer = 0.0
        self.dashes_used = 0
        self.dash_trail.clear()
        self._buffer_dir = Direction.NONE
        self._buffer_timer = 0.0
        self.just_warped = False

    def trigger_dash(self) -> bool:
        """Activate Dash speed burst if off cooldown."""
        if (
            self.dash_active_timer <= 0.0
            and self.dash_cooldown_timer <= 0.0
        ):
            self.dash_active_timer = self.DASH_DURATION
            self.dash_cooldown_timer = self.dash_cooldown_max
            self.dashes_used += 1
            return True
        return False

    def handle_key(
        self,
        key: int,
        controls: Optional[Dict[str, int]] = None,
    ) -> None:
        """Update next movement direction and 120ms turn buffer."""
        d: Optional[str] = None
        if controls is not None:
            ctrl_map = {
                controls.get("move_up", pygame.K_UP): Direction.UP,
                controls.get("move_down", pygame.K_DOWN): Direction.DOWN,
                controls.get("move_left", pygame.K_LEFT): Direction.LEFT,
                controls.get("move_right", pygame.K_RIGHT): Direction.RIGHT,
            }
            d = ctrl_map.get(key)
        if d is None:
            d = self.KEY_MAP.get(key)
        if d is not None:
            self.next_direction = d
            self._buffer_dir = d
            self._buffer_timer = self.INPUT_BUFFER_WINDOW

    def respawn(self, spawn_x: int, spawn_y: int) -> None:
        """Reset player position, direction, and facing angle."""
        self.set_grid_pos(spawn_x, spawn_y)
        self.current_direction = Direction.NONE
        self.next_direction = Direction.NONE
        self.data.direction = Direction.RIGHT
        self.visual_angle = 0.0
        self._target_angle = 0.0
        self.anim_frame = 1
        self._buffer_dir = Direction.NONE
        self._buffer_timer = 0.0
        self.dash_active_timer = 0.0
        self.dash_trail.clear()
        self.just_warped = False

    def _step_visual_angle(self, dt: float) -> None:
        """Smoothly rotate visual_angle along shortest arc to target."""
        diff = (self._target_angle - self.visual_angle + 180.0) % 360.0 - 180.0
        max_step = self.TURN_SPEED_DEG * max(0.0, dt)
        if abs(diff) <= max_step:
            self.visual_angle = self._target_angle % 360.0
        elif diff > 0.0:
            self.visual_angle = (self.visual_angle + max_step) % 360.0
        else:
            self.visual_angle = (self.visual_angle - max_step) % 360.0

    def update(
        self,
        board: MazeBoard,
        game_state: GameState,
        dt: float = 1.0 / 60.0,
    ) -> Optional[int]:
        """Advance player, smooth angle, Dash timers, and consume items."""
        if self._buffer_timer > 0.0:
            self._buffer_timer = max(0.0, self._buffer_timer - dt)
            if self._buffer_dir != Direction.NONE:
                self.next_direction = self._buffer_dir
        if self.dash_active_timer > 0.0:
            self.dash_active_timer = max(0.0, self.dash_active_timer - dt)
            self.dash_trail.append(
                (self.pixel_x, self.pixel_y, self.visual_angle)
            )
            if len(self.dash_trail) > 5:
                self.dash_trail.pop(0)
        else:
            if self.dash_trail:
                self.dash_trail.pop(0)
            if self.dash_cooldown_timer > 0.0:
                self.dash_cooldown_timer = max(
                    0.0, self.dash_cooldown_timer - dt
                )

        dash_mult = (
            self.DASH_SPEED_MULT if self.dash_active_timer > 0.0 else 1.0
        )
        self.speed_multiplier = self.base_speed_multiplier * dash_mult

        prev_px, prev_py = self.pixel_x, self.pixel_y
        self.advance_position(board)
        moved = (
            abs(self.pixel_x - prev_px) > 1e-4
            or abs(self.pixel_y - prev_py) > 1e-4
        )
        if self.current_direction != Direction.NONE and moved:
            self.data.direction = self.current_direction
            self._target_angle = self.DIR_ANGLES.get(
                self.current_direction, self._target_angle
            )
        else:
            # Rest in natural half-open pose when stationary
            self.anim_frame = 1

        self._step_visual_angle(dt)

        eaten: Optional[int] = board.consume_tile(
            self.position.x, self.position.y
        )
        if eaten is not None and eaten in self.points:
            pts = int(round(self.points[eaten] * game_state.score_multiplier))
            game_state.score += pts
        return eaten
