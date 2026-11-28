"""Maze board generation, reachability, collectibles, and zone collapse."""

from collections import deque
import random
from typing import Deque, Dict, List, Optional, Set, Tuple

from mazegenerator import MazeGenerator

from ...d2_classes import Direction, TileType

CARDINAL: Tuple[str, str, str, str] = (
    Direction.UP,
    Direction.LEFT,
    Direction.DOWN,
    Direction.RIGHT,
)

DIR_BITS: Tuple[Tuple[str, int, int, int, int], ...] = (
    (Direction.UP, 0, -1, 1, 4),
    (Direction.RIGHT, 1, 0, 2, 8),
    (Direction.DOWN, 0, 1, 4, 1),
    (Direction.LEFT, -1, 0, 8, 2),
)


class MazeBoard:
    """Stores maze grid, wall bitmasks, collectibles, and zone bounds."""

    def __init__(
        self,
        width: int,
        height: int,
        seed: int,
        max_pacgums: int,
        super_pacgum_count: int = 0,
    ) -> None:
        """Generate maze safely, verify reachability, and place items."""
        self.width: int = max(4, width)
        self.height: int = max(4, height)
        self.seed: int = seed
        self.super_pacgum_count: int = max(0, min(4, super_pacgum_count))
        self.last_engulfed_super: bool = False
        self.last_engulfed_supers: int = 0
        self.raw_maze: List[List[int]] = self.generate_raw_maze(
            self.width, self.height, seed
        )
        self.grid: List[List[int]] = [
            [TileType.EMPTY] * self.width for _ in range(self.height)
        ]
        for y in range(self.height):
            for x in range(self.width):
                if (self.raw_maze[y][x] & 0xF) == 15:
                    self.grid[y][x] = TileType.WALL

        self.zone_min_x: int = 0
        self.zone_max_x: int = self.width - 1
        self.zone_min_y: int = 0
        self.zone_max_y: int = self.height - 1
        self.collapsed_tiles: Set[Tuple[int, int]] = set()
        self.layout_version: int = 0

        self.warp_row: Optional[int] = None
        self.warp_active: bool = False
        self.keys: Set[Tuple[int, int]] = set()
        self.escape_door: Optional[Tuple[int, int]] = None
        self.powerups: Dict[Tuple[int, int], int] = {}

        self.remaining_pacgums: int = 0
        self.initial_pacgums: int = 0
        self.super_pacgums: Set[Tuple[int, int]] = set()
        self.spawn_pos: Tuple[int, int] = self.find_nearest_open(
            self.width // 2, self.height // 2
        )
        self.reachable: Set[Tuple[int, int]] = self._compute_reachable(
            self.spawn_pos[0], self.spawn_pos[1]
        )
        self._carve_warp_tunnel()
        self.corner_spawns: List[Tuple[int, int]] = (
            self._compute_corner_spawns()
        )
        self.populate_collectibles(max_pacgums)

    @property
    def safe_width(self) -> int:
        """Return current active safe-zone width in tiles."""
        return max(0, self.zone_max_x - self.zone_min_x + 1)

    @property
    def safe_height(self) -> int:
        """Return current active safe-zone height in tiles."""
        return max(0, self.zone_max_y - self.zone_min_y + 1)

    def _is_valid_raw_maze(self, raw: object) -> bool:
        """Verify raw maze has expected dimensions and integer bitmasks."""
        if not isinstance(raw, list) or len(raw) != self.height:
            return False
        for row in raw:
            if not isinstance(row, list) or len(row) != self.width:
                return False
            if any(not isinstance(cell, int) for cell in row):
                return False
        return True

    def _build_fallback_maze(
        self, width: int, height: int, seed: int
    ) -> List[List[int]]:
        """Build a guaranteed-connected braided fallback maze."""
        rng = random.Random(seed)
        raw: List[List[int]] = [[15] * width for _ in range(height)]
        visited: List[List[bool]] = [[False] * width for _ in range(height)]
        dirs: Tuple[Tuple[int, int, int, int], ...] = (
            (0, -1, 1, 4),
            (1, 0, 2, 8),
            (0, 1, 4, 1),
            (-1, 0, 8, 2),
        )

        stack: List[Tuple[int, int]] = [(0, 0)]
        visited[0][0] = True
        while stack:
            cx, cy = stack[-1]
            neighbors: List[Tuple[int, int, int, int]] = []
            for dx, dy, bit, opp in dirs:
                nx, ny = cx + dx, cy + dy
                if (
                    0 <= nx < width
                    and 0 <= ny < height
                    and not visited[ny][nx]
                ):
                    neighbors.append((nx, ny, bit, opp))
            if not neighbors:
                stack.pop()
                continue
            nx, ny, bit, opp = rng.choice(neighbors)
            raw[cy][cx] &= ~bit
            raw[ny][nx] &= ~opp
            visited[ny][nx] = True
            stack.append((nx, ny))

        # Braid dead-ends so entities cannot get trapped in single exits.
        for y in range(height):
            for x in range(width):
                while bin(raw[y][x] & 0xF).count("1") >= 3:
                    options: List[Tuple[int, int, int, int]] = []
                    for dx, dy, bit, opp in dirs:
                        nx, ny = x + dx, y + dy
                        if (
                            0 <= nx < width
                            and 0 <= ny < height
                            and (raw[y][x] & bit)
                        ):
                            options.append((nx, ny, bit, opp))
                    if not options:
                        break
                    nx, ny, bit, opp = rng.choice(options)
                    raw[y][x] &= ~bit
                    raw[ny][nx] &= ~opp
        return raw

    def generate_raw_maze(
        self, width: int, height: int, seed: int
    ) -> List[List[int]]:
        """Invoke external MazeGenerator safely with a connected fallback."""
        try:
            gen = MazeGenerator(
                size=(width, height), seed=seed, perfect=False
            )
            raw: List[List[int]] = gen.maze
            if self._is_valid_raw_maze(raw) and any(
                (cell & 0xF) != 15 for row in raw for cell in row
            ):
                return raw
        except Exception:
            pass
        return self._build_fallback_maze(width, height, seed)

    def _carve_warp_tunnel(self) -> None:
        """Carve a horizontal wrap-around warp tunnel pair on a central row."""
        if self.width < 6 or self.height < 5:
            return
        ty = self.height // 2
        left_x = 0
        right_x = self.width - 1
        self.grid[ty][left_x] = TileType.EMPTY
        self.grid[ty][right_x] = TileType.EMPTY
        self.raw_maze[ty][left_x] &= ~8  # Open LEFT portal
        self.raw_maze[ty][right_x] &= ~2  # Open RIGHT portal
        if (left_x, ty) not in self.reachable:
            for step_x in range(0, min(self.width - 1, 4)):
                self._carve_passage(step_x, ty, step_x + 1, ty)
                if (step_x + 1, ty) in self.reachable:
                    break
        if (right_x, ty) not in self.reachable:
            for step_x in range(right_x, max(0, right_x - 4), -1):
                self._carve_passage(step_x, ty, step_x - 1, ty)
                if (step_x - 1, ty) in self.reachable:
                    break
        self.warp_row = ty
        self.warp_active = True
        self._ensure_safe_zone_connectivity({self.spawn_pos})

    def _compute_reachable(
        self, start_x: int, start_y: int
    ) -> Set[Tuple[int, int]]:
        """Return all cells reachable via open corridors from start."""
        if self.is_wall(start_x, start_y):
            return set()
        queue: Deque[Tuple[int, int]] = deque([(start_x, start_y)])
        visited: Set[Tuple[int, int]] = {(start_x, start_y)}
        while queue:
            cx, cy = queue.popleft()
            for d in CARDINAL:
                if self.can_move(cx, cy, d):
                    dx, dy = Direction.VECTORS[d]
                    nx, ny = cx + dx, cy + dy
                    if (
                        self.warp_active
                        and self.warp_row == cy
                        and (nx < 0 or nx >= self.width)
                    ):
                        nx = nx % self.width
                    if (nx, ny) not in visited:
                        visited.add((nx, ny))
                        queue.append((nx, ny))
        return visited

    def _find_nearest_reachable(
        self, target_x: int, target_y: int
    ) -> Tuple[int, int]:
        """Return reachable cell closest (Manhattan) to target coordinates."""
        if not self.reachable:
            return self.find_nearest_open(target_x, target_y)
        return min(
            self.reachable,
            key=lambda p: abs(p[0] - target_x) + abs(p[1] - target_y),
        )

    def _compute_corner_spawns(self) -> List[Tuple[int, int]]:
        """Pick 4 reachable corner-most cells for ghosts and super-pacgums."""
        targets = (
            (0, 0),
            (self.width - 1, 0),
            (0, self.height - 1),
            (self.width - 1, self.height - 1),
        )
        chosen: List[Tuple[int, int]] = []
        used: Set[Tuple[int, int]] = set()
        for tx, ty in targets:
            candidates = [p for p in self.reachable if p not in used]
            if not candidates:
                candidates = list(self.reachable) or [self.spawn_pos]
            pos = min(
                candidates,
                key=lambda p: (
                    abs(p[0] - tx) + abs(p[1] - ty),
                    p == self.spawn_pos,
                ),
            )
            chosen.append(pos)
            used.add(pos)
        return chosen

    def _selected_super_corners(self) -> List[Tuple[int, int]]:
        """Return corner coordinates that receive Super-Pacgums."""
        if self.super_pacgum_count <= 0 or not self.corner_spawns:
            return []
        if self.super_pacgum_count >= 4:
            return list(self.corner_spawns)
        if self.super_pacgum_count == 2 and len(self.corner_spawns) >= 4:
            return [self.corner_spawns[0], self.corner_spawns[3]]
        if self.super_pacgum_count == 3 and len(self.corner_spawns) >= 4:
            return [
                self.corner_spawns[0],
                self.corner_spawns[1],
                self.corner_spawns[3],
            ]
        return [self.corner_spawns[0]]

    def populate_collectibles(self, max_pacgums: int) -> None:
        """Place regular pacgums in reachable corridors (0 super-pacgums)."""
        rng = random.Random(self.seed)
        corners_set = set(self.corner_spawns)
        excluded = corners_set | {self.spawn_pos}
        regular = sorted(
            pos for pos in self.reachable if pos not in excluded
        )
        count = min(max(0, max_pacgums), len(regular))

        for x, y in rng.sample(regular, count):
            self.grid[y][x] = TileType.PACGUM
            self.remaining_pacgums += 1

        self.super_pacgums.clear()
        self.initial_pacgums = max(1, self.remaining_pacgums)

    def is_in_bounds(self, x: int, y: int) -> bool:
        """Check if coordinates are inside board boundaries."""
        return 0 <= x < self.width and 0 <= y < self.height

    def is_in_safe_zone(self, x: int, y: int) -> bool:
        """Check if coordinates are inside the active non-storm zone."""
        return (
            self.zone_min_x <= x <= self.zone_max_x
            and self.zone_min_y <= y <= self.zone_max_y
        )

    def is_wall(self, x: int, y: int) -> bool:
        """Return True if cell is out of bounds or a solid block wall."""
        return not self.is_in_bounds(x, y) or self.grid[y][x] == TileType.WALL

    def can_move(self, x: int, y: int, direction: str) -> bool:
        """Check if movement from (x, y) in direction is unobstructed."""
        if direction == Direction.NONE:
            return True
        if self.warp_active and self.warp_row == y:
            if x == 0 and direction == Direction.LEFT:
                return not self.is_wall(self.width - 1, y)
            if x == self.width - 1 and direction == Direction.RIGHT:
                return not self.is_wall(0, y)
        if (
            not self.is_in_bounds(x, y)
            or self.raw_maze[y][x] & Direction.WALL_BITS[direction]
        ):
            return False
        dx, dy = Direction.VECTORS[direction]
        return not self.is_wall(x + dx, y + dy)

    def has_valid_exit(self, x: int, y: int) -> bool:
        """Return True if walkable cell has at least one open corridor exit."""
        if self.is_wall(x, y):
            return False
        return any(self.can_move(x, y, d) for d in CARDINAL)

    def place_super_pacgum(self, x: int, y: int) -> bool:
        """Place a single Super-Pacgum on a walkable empty safe-zone tile."""
        if (
            not self.is_in_safe_zone(x, y)
            or self.is_wall(x, y)
            or (x, y) not in self.reachable
            or not self.has_valid_exit(x, y)
            or self.grid[y][x] != TileType.EMPTY
        ):
            return False
        self.grid[y][x] = TileType.SUPER_PACGUM
        self.super_pacgums.add((x, y))
        return True

    def clear_super_pacgums(self) -> None:
        """Remove all active Super-Pacgums from the board grid."""
        for sx, sy in list(self.super_pacgums):
            if (
                self.is_in_bounds(sx, sy)
                and self.grid[sy][sx] == TileType.SUPER_PACGUM
            ):
                self.grid[sy][sx] = TileType.EMPTY
        self.super_pacgums.clear()

    def spawn_keys(self, count: int = 3) -> List[Tuple[int, int]]:
        """Place spread-out Keys at walkable tiles across the maze."""
        self.keys.clear()
        pool = [
            pos
            for pos in self.reachable
            if pos != self.spawn_pos
            and self.is_in_safe_zone(pos[0], pos[1])
            and self.has_valid_exit(pos[0], pos[1])
            and self.grid[pos[1]][pos[0]] in (TileType.EMPTY, TileType.PACGUM)
        ]
        if not pool:
            return []
        chosen: List[Tuple[int, int]] = []
        anchors: List[Tuple[int, int]] = [self.spawn_pos]
        for _ in range(min(count, len(pool))):
            best = max(
                (p for p in pool if p not in self.keys),
                key=lambda p: min(
                    abs(p[0] - a[0]) + abs(p[1] - a[1]) for a in anchors
                ),
            )
            if self.grid[best[1]][best[0]] == TileType.PACGUM:
                self.remaining_pacgums = max(0, self.remaining_pacgums - 1)
            self.grid[best[1]][best[0]] = TileType.KEY
            self.keys.add(best)
            chosen.append(best)
            anchors.append(best)
        return chosen

    def place_escape_door(self, x: int, y: int) -> bool:
        """Place the Escape Door at (x, y) inside the active safe zone."""
        if (
            not self.is_in_safe_zone(x, y)
            or self.is_wall(x, y)
            or (x, y) not in self.reachable
        ):
            return False
        if self.grid[y][x] == TileType.PACGUM:
            self.remaining_pacgums = max(0, self.remaining_pacgums - 1)
        elif self.grid[y][x] == TileType.SUPER_PACGUM:
            self.super_pacgums.discard((x, y))
        self.grid[y][x] = TileType.ESCAPE_DOOR
        self.escape_door = (x, y)
        return True

    def place_powerup(self, x: int, y: int, ptype: int) -> bool:
        """Place a bonus power-up orb on an empty walkable safe-zone tile."""
        if (
            ptype
            not in (
                TileType.POWER_SHIELD,
                TileType.POWER_FREEZE,
                TileType.POWER_MAGNET,
            )
            or not self.is_in_safe_zone(x, y)
            or self.is_wall(x, y)
            or (x, y) not in self.reachable
            or not self.has_valid_exit(x, y)
            or self.grid[y][x] != TileType.EMPTY
        ):
            return False
        self.grid[y][x] = ptype
        self.powerups[(x, y)] = ptype
        return True

    def consume_tile(self, x: int, y: int) -> Optional[int]:
        """Consume pacgum/key/powerup; decrement count only for regular."""
        if not self.is_in_bounds(x, y):
            return None
        val = self.grid[y][x]
        if val == TileType.PACGUM:
            self.grid[y][x] = TileType.EMPTY
            self.remaining_pacgums = max(0, self.remaining_pacgums - 1)
            return val
        if val == TileType.SUPER_PACGUM:
            self.grid[y][x] = TileType.EMPTY
            self.super_pacgums.discard((x, y))
            return val
        if val == TileType.KEY:
            self.grid[y][x] = TileType.EMPTY
            self.keys.discard((x, y))
            return val
        if val in (
            TileType.POWER_SHIELD,
            TileType.POWER_FREEZE,
            TileType.POWER_MAGNET,
        ):
            self.grid[y][x] = TileType.EMPTY
            self.powerups.pop((x, y), None)
            return val
        if val == TileType.ESCAPE_DOOR:
            return val
        return None

    def find_nearest_open(self, start_x: int, start_y: int) -> Tuple[int, int]:
        """Find closest walkable cell starting from given coordinates."""
        sx = max(0, min(self.width - 1, start_x))
        sy = max(0, min(self.height - 1, start_y))
        queue: Deque[Tuple[int, int]] = deque([(sx, sy)])
        visited: Set[Tuple[int, int]] = {(sx, sy)}

        while queue:
            cx, cy = queue.popleft()
            if not self.is_wall(cx, cy):
                return cx, cy
            for d in CARDINAL:
                dx, dy = Direction.VECTORS[d]
                nx, ny = cx + dx, cy + dy
                if self.is_in_bounds(nx, ny) and (nx, ny) not in visited:
                    visited.add((nx, ny))
                    queue.append((nx, ny))
        return sx, sy

    def find_nearest_safe_open(self, x: int, y: int) -> Tuple[int, int]:
        """Find closest reachable walkable cell inside the active safe zone."""
        cx = (self.zone_min_x + self.zone_max_x) // 2
        cy = (self.zone_min_y + self.zone_max_y) // 2
        if self.reachable:
            safe_cells = [
                p
                for p in self.reachable
                if self.is_in_safe_zone(p[0], p[1])
                and not self.is_wall(p[0], p[1])
                and self.has_valid_exit(p[0], p[1])
            ]
            pool = safe_cells if safe_cells else list(self.reachable)
            return min(
                pool,
                key=lambda p: (
                    abs(p[0] - x) + abs(p[1] - y),
                    abs(p[0] - cx) + abs(p[1] - cy),
                ),
            )
        clamped_x = max(self.zone_min_x, min(self.zone_max_x, x))
        clamped_y = max(self.zone_min_y, min(self.zone_max_y, y))
        return self.find_nearest_open(clamped_x, clamped_y)

    def find_spawn_position(self) -> Tuple[int, int]:
        """Return reachable center walkable cell for Pac-Man."""
        return self.spawn_pos

    def find_corner_spawn(self, corner_index: int) -> Tuple[int, int]:
        """Return reachable walkable cell nearest to one of the 4 corners."""
        if 0 <= corner_index < len(self.corner_spawns):
            return self.corner_spawns[corner_index]
        corners = (
            (0, 0),
            (self.width - 1, 0),
            (0, self.height - 1),
            (self.width - 1, self.height - 1),
        )
        return self._find_nearest_reachable(*corners[corner_index % 4])

    def can_collapse_zone(
        self, target_w: int = 16, target_h: int = 10
    ) -> bool:
        """Return True if the active safe zone can shrink further."""
        shrink_x = self.safe_width > target_w and (
            self.zone_max_x - self.zone_min_x >= 2
        )
        shrink_y = self.safe_height > target_h and (
            self.zone_max_y - self.zone_min_y >= 2
        )
        return shrink_x or shrink_y

    def get_next_collapse_ring(
        self, target_w: int = 16, target_h: int = 10
    ) -> Set[Tuple[int, int]]:
        """Return coordinates of the perimeter ring about to collapse."""
        ring: Set[Tuple[int, int]] = set()
        shrink_x = self.safe_width > target_w and (
            self.zone_max_x - self.zone_min_x >= 2
        )
        shrink_y = self.safe_height > target_h and (
            self.zone_max_y - self.zone_min_y >= 2
        )
        if shrink_x:
            for y in range(self.zone_min_y, self.zone_max_y + 1):
                ring.add((self.zone_min_x, y))
                ring.add((self.zone_max_x, y))
        if shrink_y:
            for x in range(self.zone_min_x, self.zone_max_x + 1):
                ring.add((x, self.zone_min_y))
                ring.add((x, self.zone_max_y))
        return ring

    def _carve_passage(
        self, ax: int, ay: int, bx: int, by: int
    ) -> None:
        """Open a direct corridor step between adjacent cells."""
        for _, dx, dy, bit, opp in DIR_BITS:
            if ax + dx == bx and ay + dy == by:
                self.raw_maze[ay][ax] &= ~bit
                self.raw_maze[by][bx] &= ~opp
                if self.grid[ay][ax] == TileType.WALL:
                    self.grid[ay][ax] = TileType.EMPTY
                if self.grid[by][bx] == TileType.WALL:
                    self.grid[by][bx] = TileType.EMPTY
                break

    def _ensure_safe_zone_connectivity(
        self, anchor_candidates: Optional[Set[Tuple[int, int]]] = None
    ) -> None:
        """Seal storm edges and merge all pockets into 1 connected zone."""
        for y in range(self.zone_min_y, self.zone_max_y + 1):
            for x in range(self.zone_min_x, self.zone_max_x + 1):
                if self.grid[y][x] == TileType.WALL:
                    continue
                for _, dx, dy, bit, opp in DIR_BITS:
                    nx, ny = x + dx, y + dy
                    if not self.is_in_safe_zone(nx, ny) or self.is_wall(
                        nx, ny
                    ):
                        self.raw_maze[y][x] |= bit
                    elif (self.raw_maze[y][x] & bit) or (
                        self.raw_maze[ny][nx] & opp
                    ):
                        self.raw_maze[y][x] |= bit
                        self.raw_maze[ny][nx] |= opp

        open_cells: Set[Tuple[int, int]] = {
            (x, y)
            for y in range(self.zone_min_y, self.zone_max_y + 1)
            for x in range(self.zone_min_x, self.zone_max_x + 1)
            if self.grid[y][x] != TileType.WALL
        }
        if not open_cells:
            cx = (self.zone_min_x + self.zone_max_x) // 2
            cy = (self.zone_min_y + self.zone_max_y) // 2
            self.grid[cy][cx] = TileType.EMPTY
            self.raw_maze[cy][cx] = 0
            open_cells.add((cx, cy))

        # Eliminate single-tile 0-exit traps inside the active safe zone.
        for ox, oy in list(open_cells):
            if self.has_valid_exit(ox, oy):
                continue
            neighbors = [
                (ox + dx, oy + dy)
                for _, dx, dy, _, _ in DIR_BITS
                if self.is_in_safe_zone(ox + dx, oy + dy)
            ]
            if not neighbors:
                continue
            target = next(
                (nb for nb in neighbors if nb in open_cells), neighbors[0]
            )
            self._carve_passage(ox, oy, target[0], target[1])
            open_cells.add(target)

        anchor: Optional[Tuple[int, int]] = None
        if anchor_candidates:
            for pos in anchor_candidates:
                if pos in open_cells:
                    anchor = pos
                    break
        if anchor is None:
            cx = (self.zone_min_x + self.zone_max_x) // 2
            cy = (self.zone_min_y + self.zone_max_y) // 2
            anchor = min(
                open_cells,
                key=lambda p: abs(p[0] - cx) + abs(p[1] - cy),
            )

        visited = self._compute_reachable(anchor[0], anchor[1])
        unreachable = open_cells - visited
        while unreachable:
            adj_pair: Optional[Tuple[Tuple[int, int], Tuple[int, int]]] = None
            for ux, uy in unreachable:
                for d in CARDINAL:
                    dx, dy = Direction.VECTORS[d]
                    nb = (ux + dx, uy + dy)
                    if nb in visited and self.is_in_safe_zone(nb[0], nb[1]):
                        adj_pair = ((ux, uy), nb)
                        break
                if adj_pair is not None:
                    break

            if adj_pair is not None:
                (ux, uy), (vx, vy) = adj_pair
                self._carve_passage(ux, uy, vx, vy)
            else:
                # Separated by solid internal wall(s); carve inside safe zone.
                best_pair = min(
                    ((u, v) for u in unreachable for v in visited),
                    key=lambda pair: (
                        abs(pair[0][0] - pair[1][0])
                        + abs(pair[0][1] - pair[1][1])
                    ),
                )
                (ux, uy), (vx, vy) = best_pair
                cur_x, cur_y = ux, uy
                while (cur_x, cur_y) != (vx, vy):
                    step_x = 1 if vx > cur_x else (-1 if vx < cur_x else 0)
                    nx = cur_x + step_x
                    ny = (
                        cur_y
                        if nx != cur_x
                        else cur_y + (1 if vy > cur_y else -1)
                    )
                    self._carve_passage(cur_x, cur_y, nx, ny)
                    open_cells.add((nx, ny))
                    cur_x, cur_y = nx, ny

            visited = self._compute_reachable(anchor[0], anchor[1])
            unreachable = open_cells - visited

        self.reachable = visited

    def _reconcile_collectibles(self) -> None:
        """Recompute regular pacgums, super-pacgums, and powerups."""
        total = 0
        supers: Set[Tuple[int, int]] = set()
        pups: Dict[Tuple[int, int], int] = {}
        for y in range(self.height):
            row = self.grid[y]
            for x in range(self.width):
                val = row[x]
                if val == TileType.PACGUM:
                    total += 1
                elif val == TileType.SUPER_PACGUM:
                    supers.add((x, y))
                elif val in (
                    TileType.POWER_SHIELD,
                    TileType.POWER_FREEZE,
                    TileType.POWER_MAGNET,
                ):
                    pups[(x, y)] = val
        self.remaining_pacgums = total
        self.super_pacgums = supers
        self.powerups = pups

    def collapse_zone_ring(
        self,
        target_w: int = 16,
        target_h: int = 10,
        protected_positions: Optional[Set[Tuple[int, int]]] = None,
    ) -> Set[Tuple[int, int]]:
        """Collapse outer safe-zone ring and relocate regular pacgums."""
        self.last_engulfed_super = False
        self.last_engulfed_supers = 0
        ring = self.get_next_collapse_ring(target_w, target_h)
        if not ring:
            return set()

        shrink_x = self.safe_width > target_w and (
            self.zone_max_x - self.zone_min_x >= 2
        )
        shrink_y = self.safe_height > target_h and (
            self.zone_max_y - self.zone_min_y >= 2
        )

        displaced_regular = 0
        displaced_keys = 0
        displaced_powerups: List[int] = []
        displaced_door = False
        for cx, cy in ring:
            val = self.grid[cy][cx]
            if val == TileType.PACGUM:
                displaced_regular += 1
            elif val == TileType.SUPER_PACGUM:
                self.last_engulfed_super = True
                self.last_engulfed_supers += 1
            elif val == TileType.KEY:
                displaced_keys += 1
                self.keys.discard((cx, cy))
            elif val in (
                TileType.POWER_SHIELD,
                TileType.POWER_FREEZE,
                TileType.POWER_MAGNET,
            ):
                displaced_powerups.append(val)
                self.powerups.pop((cx, cy), None)
            elif val == TileType.ESCAPE_DOOR:
                displaced_door = True
                self.escape_door = None
            self.grid[cy][cx] = TileType.WALL
            self.raw_maze[cy][cx] = 15
            self.super_pacgums.discard((cx, cy))
            self.collapsed_tiles.add((cx, cy))

        if shrink_x:
            self.zone_min_x += 1
            self.zone_max_x -= 1
            self.warp_active = False
        if shrink_y:
            self.zone_min_y += 1
            self.zone_max_y -= 1
            if (
                self.warp_row is not None
                and not (self.zone_min_y <= self.warp_row <= self.zone_max_y)
            ):
                self.warp_active = False

        self._ensure_safe_zone_connectivity(protected_positions)

        if (
            not self.is_in_safe_zone(self.spawn_pos[0], self.spawn_pos[1])
            or self.spawn_pos not in self.reachable
            or not self.has_valid_exit(self.spawn_pos[0], self.spawn_pos[1])
        ):
            self.spawn_pos = self.find_nearest_safe_open(
                self.spawn_pos[0], self.spawn_pos[1]
            )

        protected = protected_positions or set()
        empty_unprotected = sorted(
            pos
            for pos in self.reachable
            if self.grid[pos[1]][pos[0]] == TileType.EMPTY
            and pos not in protected
        )
        empty_protected = sorted(
            pos
            for pos in self.reachable
            if self.grid[pos[1]][pos[0]] == TileType.EMPTY
            and pos in protected
        )
        rng = random.Random(self.seed + (self.layout_version + 1) * 7919)
        rng.shuffle(empty_unprotected)
        rng.shuffle(empty_protected)
        candidates = empty_unprotected + empty_protected

        idx = 0
        if displaced_door and idx < len(candidates):
            dx_pos, dy_pos = candidates[idx]
            idx += 1
            self.grid[dy_pos][dx_pos] = TileType.ESCAPE_DOOR
            self.escape_door = (dx_pos, dy_pos)
        for _ in range(displaced_keys):
            if idx >= len(candidates):
                break
            kx, ky = candidates[idx]
            idx += 1
            self.grid[ky][kx] = TileType.KEY
            self.keys.add((kx, ky))
        for ptype in displaced_powerups:
            if idx >= len(candidates):
                break
            ppx, ppy = candidates[idx]
            idx += 1
            self.grid[ppy][ppx] = ptype
            self.powerups[(ppx, ppy)] = ptype
        for _ in range(displaced_regular):
            if idx >= len(candidates):
                break
            px, py = candidates[idx]
            idx += 1
            self.grid[py][px] = TileType.PACGUM

        self._reconcile_collectibles()
        self.layout_version += 1
        return ring
