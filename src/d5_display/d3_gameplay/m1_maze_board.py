"""Maze board generation, reachability guarantees, and grid state."""

from collections import deque
import random
from typing import Deque, List, Optional, Set, Tuple

from mazegenerator import MazeGenerator

from ...d2_classes import Direction, TileType

CARDINAL: Tuple[str, str, str, str] = (
    Direction.UP,
    Direction.LEFT,
    Direction.DOWN,
    Direction.RIGHT,
)


class MazeBoard:
    """Stores maze grid, wall bitmasks, and collectible items."""

    def __init__(
        self,
        width: int,
        height: int,
        seed: int,
        max_pacgums: int,
    ) -> None:
        """Generate maze safely, verify reachability, and place items."""
        self.width: int = max(4, width)
        self.height: int = max(4, height)
        self.seed: int = seed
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

        self.remaining_pacgums: int = 0
        self.super_pacgums: Set[Tuple[int, int]] = set()
        self.spawn_pos: Tuple[int, int] = self.find_nearest_open(
            self.width // 2, self.height // 2
        )
        self.reachable: Set[Tuple[int, int]] = self._compute_reachable(
            self.spawn_pos[0], self.spawn_pos[1]
        )
        self.corner_spawns: List[Tuple[int, int]] = (
            self._compute_corner_spawns()
        )
        self.populate_collectibles(max_pacgums)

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

    def populate_collectibles(self, max_pacgums: int) -> None:
        """Place pacgums in reachable corridors and 4 in corners."""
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

        for cx, cy in corners_set:
            if not self.is_wall(cx, cy) and (cx, cy) != self.spawn_pos:
                self.grid[cy][cx] = TileType.SUPER_PACGUM
                self.super_pacgums.add((cx, cy))
                self.remaining_pacgums += 1

    def is_in_bounds(self, x: int, y: int) -> bool:
        """Check if coordinates are inside board boundaries."""
        return 0 <= x < self.width and 0 <= y < self.height

    def is_wall(self, x: int, y: int) -> bool:
        """Return True if cell is out of bounds or a solid block wall."""
        return not self.is_in_bounds(x, y) or self.grid[y][x] == TileType.WALL

    def can_move(self, x: int, y: int, direction: str) -> bool:
        """Check if movement from (x, y) in direction is unobstructed."""
        if direction == Direction.NONE:
            return True
        if (
            not self.is_in_bounds(x, y)
            or self.raw_maze[y][x] & Direction.WALL_BITS[direction]
        ):
            return False
        dx, dy = Direction.VECTORS[direction]
        return not self.is_wall(x + dx, y + dy)

    def consume_tile(self, x: int, y: int) -> Optional[int]:
        """Consume pacgum at (x, y) and decrement remaining count."""
        if not self.is_in_bounds(x, y):
            return None
        val = self.grid[y][x]
        if val in (TileType.PACGUM, TileType.SUPER_PACGUM):
            self.grid[y][x] = TileType.EMPTY
            self.super_pacgums.discard((x, y))
            self.remaining_pacgums = max(0, self.remaining_pacgums - 1)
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
