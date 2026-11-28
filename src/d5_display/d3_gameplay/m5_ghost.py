"""Ghost AI controller implementing classic arcade targeting and states."""

from typing import Dict, List, Optional, Set, Tuple

from ...d2_classes import Direction, Ghost
from .m1_maze_board import CARDINAL, MazeBoard
from .m2_bfs import Bfs
from .m3_movement import MovementController


class GhostController(MovementController):
    """Controls autonomous behavior for Blinky, Pinky, Inky, and Clyde."""

    PRIORITIES: Dict[str, Tuple[str, str, str, str]] = {
        "blinky": CARDINAL,
        "pinky": (
            Direction.LEFT,
            Direction.UP,
            Direction.RIGHT,
            Direction.DOWN,
        ),
        "inky": (
            Direction.DOWN,
            Direction.RIGHT,
            Direction.UP,
            Direction.LEFT,
        ),
        "clyde": (
            Direction.RIGHT,
            Direction.DOWN,
            Direction.LEFT,
            Direction.UP,
        ),
    }

    def __init__(
        self,
        ghost_data: Ghost,
        spawn_corner: Tuple[int, int],
        bfs: Bfs,
        tile_size: int = 40,
        normal_speed: int = 2,
    ) -> None:
        """Initialize ghost state, home corner, and BFS pathfinder."""
        super().__init__(
            ghost_data.position, ghost_data.direction, tile_size, normal_speed
        )
        self.data: Ghost = ghost_data
        self.spawn_x, self.spawn_y = spawn_corner
        self.bfs: Bfs = bfs
        self.normal_speed: int = max(1, normal_speed)
        self.frightened_speed: int = max(1, self.normal_speed // 2)
        self.eaten_speed: int = max(
            self.normal_speed + 1, self.normal_speed * 2
        )
        self.is_eaten: bool = False
        self.is_fleeing: bool = False
        self.frightened_timer: int = 0
        self.respawn_timer: int = 0
        self._last_decision_tile: Optional[Tuple[int, int]] = None

    def set_frightened(self, duration_frames: int = 420) -> None:
        """Activate frightened state and reverse current heading."""
        if not self.is_eaten:
            self.data.is_edible = True
            self.frightened_timer = duration_frames
            self.speed = self.frightened_speed
            self.next_direction = Direction.OPPOSITES[self.current_direction]
            self._last_decision_tile = None

    def make_eaten(self) -> None:
        """Mark ghost as eaten so eyes return swiftly to spawn point."""
        self.is_eaten = True
        self.is_fleeing = False
        self.data.is_edible = False
        self.frightened_timer = 0
        self.speed = self.eaten_speed
        self._last_decision_tile = None

    def reset_to_spawn(self) -> None:
        """Return ghost immediately to its starting corner."""
        self.set_grid_pos(self.spawn_x, self.spawn_y)
        self.current_direction = Direction.UP
        self.next_direction = Direction.UP
        self.is_eaten = False
        self.is_fleeing = False
        self.data.is_edible = False
        self.frightened_timer = 0
        self.respawn_timer = 0
        self.speed = self.normal_speed
        self._last_decision_tile = None

    def get_target_tile(
        self,
        player_x: int,
        player_y: int,
        player_dir: str,
        blinky_pos: Tuple[int, int],
    ) -> Tuple[int, int]:
        """Calculate target cell according to active state and type."""
        if self.is_eaten:
            return self.spawn_x, self.spawn_y

        p_dir: str = (
            player_dir if player_dir != Direction.NONE else Direction.RIGHT
        )
        dx, dy = Direction.VECTORS[p_dir]
        if self.data.ghost_type == "pinky":
            return player_x + 4 * dx, player_y + 4 * dy
        if self.data.ghost_type == "inky":
            px: int = player_x + 2 * dx
            py: int = player_y + 2 * dy
            return 2 * px - blinky_pos[0], 2 * py - blinky_pos[1]
        return player_x, player_y

    def choose_next_direction(
        self,
        board: MazeBoard,
        gx: int,
        gy: int,
        player_x: int,
        player_y: int,
        target: Tuple[int, int],
        occupied: Set[Tuple[int, int]],
    ) -> None:
        """Select optimal valid corridor direction without reversing."""
        fleeing: bool = False
        dist_map: Dict[Tuple[int, int], int] = {}
        if not self.is_eaten and (
            self.data.is_edible or self.data.ghost_type == "clyde"
        ):
            dist_map = self.bfs.get_distance_map(board, player_x, player_y)
            fleeing = self.data.is_edible or (
                self.data.ghost_type == "clyde"
                and dist_map.get((gx, gy), 999) <= 8
            )

        just_fled: bool = fleeing and not self.is_fleeing
        self.is_fleeing = fleeing
        forbidden: str = (
            Direction.NONE
            if just_fled
            else Direction.OPPOSITES[self.current_direction]
        )

        order: Tuple[str, str, str, str] = self.PRIORITIES[
            self.data.ghost_type
        ]
        valid: List[str] = [
            d for d in order if d != forbidden and board.can_move(gx, gy, d)
        ]
        if (
            not valid
            and forbidden != Direction.NONE
            and board.can_move(gx, gy, forbidden)
        ):
            valid = [forbidden]
        if not valid:
            return

        if not dist_map:
            dist_map = self.bfs.get_distance_map(board, target[0], target[1])

        best_dir: str = valid[0]
        best_cost: int = 999999
        for d in valid:
            dx, dy = Direction.VECTORS[d]
            npos: Tuple[int, int] = (gx + dx, gy + dy)
            dist: int = dist_map.get(npos, 999999)
            cost: int = -dist if fleeing else dist
            if not self.is_eaten and npos in occupied:
                cost += 3
            if cost < best_cost:
                best_cost = cost
                best_dir = d
        self.next_direction = best_dir

    def update(
        self,
        board: MazeBoard,
        player_x: int,
        player_y: int,
        player_dir: str,
        blinky_pos: Tuple[int, int],
        occupied: Set[Tuple[int, int]],
    ) -> None:
        """Update timers, decide once per intersection, and move."""
        if self.data.is_edible:
            self.frightened_timer -= 1
            if self.frightened_timer <= 0:
                self.data.is_edible = False
                self.speed = self.normal_speed

        if self.respawn_timer > 0:
            self.respawn_timer -= 1
            if self.respawn_timer == 0:
                self.reset_to_spawn()
            return

        gx, gy = self.get_grid_coords()
        if (gx, gy) != self._last_decision_tile:
            self._last_decision_tile = None

        if self.is_near_center():
            if self.is_eaten and (gx, gy) == (self.spawn_x, self.spawn_y):
                self.set_grid_pos(self.spawn_x, self.spawn_y)
                self.current_direction = Direction.NONE
                self.next_direction = Direction.NONE
                self.respawn_timer = 180
                self._last_decision_tile = None
                return
            if (
                self._last_decision_tile != (gx, gy)
                or self.current_direction == Direction.NONE
            ):
                target: Tuple[int, int] = self.get_target_tile(
                    player_x, player_y, player_dir, blinky_pos
                )
                self.choose_next_direction(
                    board, gx, gy, player_x, player_y, target, occupied
                )
                self._last_decision_tile = (gx, gy)

        self.advance_position(board)
        self.data.direction = self.current_direction
