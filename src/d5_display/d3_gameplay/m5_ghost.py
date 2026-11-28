"""Adaptive multi-agent Ghost AI with habit learning and tunnel slowdown."""

from typing import Dict, List, Optional, Set, Tuple

from ...d2_classes import Direction, Ghost, TileType
from .m1_maze_board import CARDINAL, MazeBoard
from .m2_bfs import Bfs, PlayerHabitTracker
from .m3_movement import MovementController


class GhostController(MovementController):
    """Controls adaptive tactical AI for Blinky, Pinky, Inky, and Clyde."""

    TUNNEL_SLOW_DURATION: float = 2.5
    TUNNEL_SLOW_FACTOR: float = 0.55  # 45% speed reduction while active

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
        speed_multiplier: float = 1.0,
        ai_aggression: float = 0.75,
    ) -> None:
        """Initialize ghost state, home corner, speed, and pathfinder."""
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
        self.base_speed_multiplier: float = max(0.2, speed_multiplier)
        self.ai_aggression: float = ai_aggression
        self.speed_multiplier = self.base_speed_multiplier
        self.elroy_tier: int = 0
        self.elroy_factor: float = 1.0
        self.ultimate_overdrive: bool = False
        self.tunnel_slow_timer: float = 0.0
        self.is_eaten: bool = False
        self.is_fleeing: bool = False
        self.frightened_timer: int = 0
        self.respawn_timer: int = 0
        self.claimed_path: List[Tuple[int, int]] = []
        self.planned_path: List[Tuple[int, int]] = []
        self.current_target: Tuple[int, int] = spawn_corner
        self._last_decision_tile: Optional[Tuple[int, int]] = None

    def set_base_speed_multiplier(self, mult: float) -> None:
        """Update difficulty speed scaling while preserving active state."""
        self.base_speed_multiplier = max(0.2, mult)
        self._sync_effective_speed()

    def _sync_effective_speed(self) -> None:
        """Compute active speed_multiplier from state, Elroy, and tunnel."""
        if self.is_eaten:
            self.speed_multiplier = 1.0
            return
        if self.data.is_edible:
            base = min(1.0, self.base_speed_multiplier)
            self.speed_multiplier = (
                base * self.TUNNEL_SLOW_FACTOR
                if self.tunnel_slow_timer > 0.0
                else base
            )
            return
        mult = self.base_speed_multiplier * self.elroy_factor
        if self.ultimate_overdrive:
            mult *= 1.15
        if self.tunnel_slow_timer > 0.0:
            mult *= self.TUNNEL_SLOW_FACTOR
        self.speed_multiplier = mult

    def update_elroy_state(
        self,
        remaining_pacgums: int,
        initial_pacgums: int,
        elroy_boost: float = 1.15,
    ) -> None:
        """Activate Cruise Elroy speed boost on Blinky when pacgums run low."""
        if (
            self.data.ghost_type != "blinky"
            or self.is_eaten
            or self.data.is_edible
        ):
            self.elroy_tier = 0
            self.elroy_factor = 1.0
            self._sync_effective_speed()
            return

        total = max(1, initial_pacgums)
        tier1_thresh = max(6, int(total * 0.18))
        tier2_thresh = max(3, int(total * 0.08))
        if remaining_pacgums <= tier2_thresh:
            self.elroy_tier = 2
            self.elroy_factor = elroy_boost
        elif remaining_pacgums <= tier1_thresh:
            self.elroy_tier = 1
            self.elroy_factor = 1.0 + (elroy_boost - 1.0) * 0.5
        else:
            self.elroy_tier = 0
            self.elroy_factor = 1.0
        self._sync_effective_speed()

    def set_frightened(self, duration_frames: int = 420) -> None:
        """Activate frightened state and reverse current heading."""
        if duration_frames <= 0:
            return
        if not self.is_eaten:
            self.data.is_edible = True
            self.frightened_timer = duration_frames
            self.speed = self.frightened_speed
            self.elroy_tier = 0
            self.elroy_factor = 1.0
            self._sync_effective_speed()
            self.next_direction = Direction.OPPOSITES[self.current_direction]
            self._last_decision_tile = None
            self.claimed_path.clear()
        self.planned_path.clear()
        self.current_target = (self.spawn_x, self.spawn_y)

    def make_eaten(self) -> None:
        """Mark ghost as eaten so eyes return swiftly to spawn point."""
        self.is_eaten = True
        self.is_fleeing = False
        self.data.is_edible = False
        self.frightened_timer = 0
        self.elroy_tier = 0
        self.elroy_factor = 1.0
        self.tunnel_slow_timer = 0.0
        self.speed = self.eaten_speed
        self.speed_multiplier = 1.0
        self._last_decision_tile = None
        self.claimed_path.clear()
        self.planned_path.clear()
        self.current_target = (self.spawn_x, self.spawn_y)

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
        self.elroy_tier = 0
        self.elroy_factor = 1.0
        self.tunnel_slow_timer = 0.0
        self.just_warped = False
        self.speed = self.normal_speed
        self._sync_effective_speed()
        self._last_decision_tile = None
        self.claimed_path.clear()
        self.planned_path.clear()
        self.current_target = (self.spawn_x, self.spawn_y)

    @staticmethod
    def find_dense_pacgum_target(
        board: MazeBoard, fallback: Tuple[int, int]
    ) -> Tuple[int, int]:
        """Locate a pacgum/key inside the highest-density 5x5 sector."""
        sectors: Dict[Tuple[int, int], List[Tuple[int, int]]] = {}
        for y in range(board.zone_min_y, board.zone_max_y + 1):
            row = board.grid[y]
            for x in range(board.zone_min_x, board.zone_max_x + 1):
                if row[x] in (
                    TileType.PACGUM,
                    TileType.SUPER_PACGUM,
                    TileType.KEY,
                ):
                    key = (x // 5, y // 5)
                    sectors.setdefault(key, []).append((x, y))
        if not sectors:
            return fallback
        best_cluster = max(sectors.values(), key=len)
        cx = sum(p[0] for p in best_cluster) / len(best_cluster)
        cy = sum(p[1] for p in best_cluster) / len(best_cluster)
        return min(
            best_cluster,
            key=lambda p: abs(p[0] - cx) + abs(p[1] - cy),
        )

    def get_target_tile(
        self,
        player_x: int,
        player_y: int,
        player_dir: str,
        blinky_pos: Tuple[int, int],
        board: Optional[MazeBoard] = None,
        pacgum_target: Optional[Tuple[int, int]] = None,
        player_dist: Optional[int] = None,
        habit_tracker: Optional[PlayerHabitTracker] = None,
    ) -> Tuple[int, int]:
        """Calculate snapped adaptive target cell for each ghost role."""
        if self.is_eaten:
            return self.spawn_x, self.spawn_y

        p_dir: str = (
            player_dir if player_dir != Direction.NONE else Direction.RIGHT
        )
        dx, dy = Direction.VECTORS[p_dir]
        raw_target: Tuple[int, int] = (player_x, player_y)

        if self.data.ghost_type == "pinky":
            ahead = 5 if self.ai_aggression >= 1.0 else 4
            tx = player_x + ahead * dx
            ty = player_y + ahead * dy
            if habit_tracker is not None and self.ai_aggression >= 0.70:
                pref = habit_tracker.preferred_direction()
                if pref is not None and pref != p_dir:
                    pdx, pdy = Direction.VECTORS[pref]
                    tx += 2 * pdx
                    ty += 2 * pdy
            raw_target = (tx, ty)
        elif self.data.ghost_type == "inky":
            px = player_x + 2 * dx
            py = player_y + 2 * dy
            raw_target = (2 * px - blinky_pos[0], 2 * py - blinky_pos[1])
        elif self.data.ghost_type == "clyde":
            retreat_range = 6 if self.ai_aggression >= 1.0 else 8
            if board is not None and board.escape_door is not None:
                raw_target = board.escape_door
            elif (
                board is not None
                and board.warp_active
                and board.warp_row is not None
                and habit_tracker is not None
                and habit_tracker.tunnel_affinity >= 0.35
                and abs(player_y - board.warp_row) <= 4
            ):
                portal_x = (
                    0
                    if player_x < board.width // 2
                    else board.width - 1
                )
                raw_target = (portal_x, board.warp_row)
            elif player_dist is not None and player_dist <= retreat_range:
                raw_target = (self.spawn_x, self.spawn_y)
            elif pacgum_target is not None:
                raw_target = pacgum_target
            elif board is not None:
                raw_target = self.find_dense_pacgum_target(
                    board, (player_x, player_y)
                )

        if board is not None:
            return board.find_nearest_safe_open(raw_target[0], raw_target[1])
        return raw_target

    def _choose_frightened_direction(
        self,
        board: MazeBoard,
        gx: int,
        gy: int,
        player_x: int,
        player_y: int,
        valid: List[str],
        occupied: Set[Tuple[int, int]],
        penalties: Optional[Dict[Tuple[int, int], float]],
    ) -> str:
        """Maximize corridor distance from Pac-Man while avoiding dead-ends."""
        dist_map = self.bfs.get_distance_map(board, player_x, player_y)
        dead_ends = self.bfs.get_dead_end_set(board)
        degrees = self.bfs.get_degree_map(board)
        pen = penalties or {}

        best_dir = valid[0]
        best_score = -1e18
        for d in valid:
            dx, dy = Direction.VECTORS[d]
            nx, ny = gx + dx, gy + dy
            if (
                board.warp_active
                and board.warp_row == gy
                and (nx < 0 or nx >= board.width)
            ):
                nx = nx % board.width
            npos = (nx, ny)
            p_dist = float(dist_map.get(npos, 0))
            score = p_dist
            if npos in dead_ends:
                score -= 25.0
            score += 0.4 * float(degrees.get(npos, 1))
            if npos in occupied:
                score -= 3.0
            score -= 0.5 * pen.get(npos, 0.0)
            if score > best_score:
                best_score = score
                best_dir = d
        self.claimed_path = []
        return best_dir

    def choose_next_direction(
        self,
        board: MazeBoard,
        gx: int,
        gy: int,
        player_x: int,
        player_y: int,
        target: Tuple[int, int],
        occupied: Set[Tuple[int, int]],
        penalties: Optional[Dict[Tuple[int, int], float]] = None,
        habit_tracker: Optional[PlayerHabitTracker] = None,
    ) -> None:
        """Select optimal valid corridor direction using adaptive A*."""
        fleeing = not self.is_eaten and self.data.is_edible
        just_fled = fleeing and not self.is_fleeing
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

        if fleeing:
            self.current_target = (gx, gy)
            self.planned_path = []
            self.next_direction = self._choose_frightened_direction(
                board, gx, gy, player_x, player_y, valid, occupied, penalties
            )
            return

        if self.is_eaten:
            self.current_target = target
            chosen_dir, path = self.bfs.find_weighted_next_dir(
                board,
                (gx, gy),
                target,
                forbidden_dir=forbidden,
                penalties=None,
                priority_order=order,
            )
            self.planned_path = path
            self.claimed_path = path[:6]
            if chosen_dir != Direction.NONE:
                self.next_direction = chosen_dir
            return

        self.current_target = target
        combined_pen: Dict[Tuple[int, int], float] = (
            dict(penalties) if penalties else {}
        )
        for occ in occupied:
            combined_pen[occ] = combined_pen.get(occ, 0.0) + 5.0

        # Apply learned escape-junction attraction (clamped inside A*).
        if habit_tracker is not None and self.ai_aggression >= 0.50:
            scale = 0.25 * self.ai_aggression
            for jpos, esc_w in habit_tracker.junction_escapes.items():
                if jpos not in occupied:
                    combined_pen[jpos] = (
                        combined_pen.get(jpos, 0.0) - min(0.7, esc_w * scale)
                    )

        chosen_dir, path = self.bfs.find_weighted_next_dir(
            board,
            (gx, gy),
            target,
            forbidden_dir=forbidden,
            penalties=combined_pen,
            priority_order=order,
        )
        self.planned_path = path
        self.claimed_path = path[:6]
        if chosen_dir != Direction.NONE:
            self.next_direction = chosen_dir

    def update(
        self,
        board: MazeBoard,
        player_x: int,
        player_y: int,
        player_dir: str,
        blinky_pos: Tuple[int, int],
        occupied: Set[Tuple[int, int]],
        penalties: Optional[Dict[Tuple[int, int], float]] = None,
        pacgum_target: Optional[Tuple[int, int]] = None,
        habit_tracker: Optional[PlayerHabitTracker] = None,
        dt: float = 1.0 / 60.0,
    ) -> None:
        """Update timers, decide once per intersection, and move."""
        if self.tunnel_slow_timer > 0.0:
            self.tunnel_slow_timer = max(0.0, self.tunnel_slow_timer - dt)
            if self.tunnel_slow_timer <= 0.0:
                self._sync_effective_speed()

        if self.data.is_edible:
            self.frightened_timer -= 1
            if self.frightened_timer <= 0:
                self.data.is_edible = False
                self.speed = self.normal_speed
                self._sync_effective_speed()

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
                self.claimed_path.clear()
                self.planned_path.clear()
                self.current_target = (self.spawn_x, self.spawn_y)
                return
            if (
                self._last_decision_tile != (gx, gy)
                or self.current_direction == Direction.NONE
            ):
                p_dist: Optional[int] = None
                if not self.is_eaten and self.data.ghost_type == "clyde":
                    dmap = self.bfs.get_distance_map(
                        board, player_x, player_y
                    )
                    p_dist = dmap.get((gx, gy), 999)
                target: Tuple[int, int] = self.get_target_tile(
                    player_x,
                    player_y,
                    player_dir,
                    blinky_pos,
                    board=board,
                    pacgum_target=pacgum_target,
                    player_dist=p_dist,
                    habit_tracker=habit_tracker,
                )
                self.choose_next_direction(
                    board,
                    gx,
                    gy,
                    player_x,
                    player_y,
                    target,
                    occupied,
                    penalties=penalties,
                    habit_tracker=habit_tracker,
                )
                self._last_decision_tile = (gx, gy)

        self.advance_position(board)
        if self.just_warped:
            self.just_warped = False
            self.tunnel_slow_timer = self.TUNNEL_SLOW_DURATION
            self._sync_effective_speed()
        self.data.direction = self.current_direction
