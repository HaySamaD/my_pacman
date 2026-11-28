"""Cached BFS, dead-end topology, and weighted A* pathfinding."""

from collections import deque
import heapq
from typing import Deque, Dict, List, Optional, Set, Tuple

from ...d2_classes import Direction
from .m1_maze_board import CARDINAL, MazeBoard


class PlayerHabitTracker:
    """Tracks live player turn habits, escape junctions, and tunnel usage."""

    def __init__(self) -> None:
        """Initialize session-wide behavioral counters."""
        self.turn_counts: Dict[str, int] = {
            Direction.UP: 0,
            Direction.DOWN: 0,
            Direction.LEFT: 0,
            Direction.RIGHT: 0,
        }
        self.junction_escapes: Dict[Tuple[int, int], float] = {}
        self.tunnel_affinity: float = 0.0
        self.reaction_frames_sum: int = 0
        self.reaction_samples: int = 0

    def record_turn(self, direction: str) -> None:
        """Record an intersection turn choice made by Pac-Man."""
        if direction in self.turn_counts:
            self.turn_counts[direction] += 1

    def preferred_direction(self) -> Optional[str]:
        """Return Pac-Man's most frequent turn direction if clear."""
        total = sum(self.turn_counts.values())
        if total < 4:
            return None
        best_dir = max(self.turn_counts, key=lambda d: self.turn_counts[d])
        if self.turn_counts[best_dir] / total >= 0.30:
            return best_dir
        return None

    def record_escape(
        self,
        pos: Tuple[int, int],
        used_tunnel: bool = False,
        used_dash: bool = False,
    ) -> None:
        """Record a junction or tunnel where Pac-Man evaded or juked ghosts."""
        weight = (
            1.0 + (1.0 if used_dash else 0.0) + (1.2 if used_tunnel else 0.0)
        )
        cur = self.junction_escapes.get(pos, 0.0)
        self.junction_escapes[pos] = min(6.0, cur + weight)
        if len(self.junction_escapes) > 48:
            oldest = min(
                self.junction_escapes, key=lambda k: self.junction_escapes[k]
            )
            self.junction_escapes.pop(oldest, None)
        if used_tunnel:
            self.tunnel_affinity = min(1.0, self.tunnel_affinity + 0.30)

    def record_near_ghost_reaction(self, frames: int) -> None:
        """Track reaction delay when a ghost closes within danger range."""
        self.reaction_frames_sum += max(1, frames)
        self.reaction_samples += 1

    def avg_reaction_frames(self) -> float:
        """Return average reaction frames (default 15.0 if unmeasured)."""
        if self.reaction_samples <= 0:
            return 15.0
        return self.reaction_frames_sum / float(self.reaction_samples)

    def decay_tick(self, dt: float) -> None:
        """Gently decay tunnel affinity so adaptation stays current."""
        if self.tunnel_affinity > 0.0:
            self.tunnel_affinity = max(0.0, self.tunnel_affinity - 0.03 * dt)

    def reset_level_spatial(self) -> None:
        """Clear per-maze junction coordinates while keeping learned habits."""
        self.junction_escapes.clear()


class Bfs:
    """Provides cached corridor distance maps, topology, and weighted A*."""

    MAX_CACHE_ENTRIES: int = 128

    def __init__(self) -> None:
        """Initialize empty pathfinding and topology caches."""
        self._cached_board: Optional[MazeBoard] = None
        self._cached_version: int = -1
        self._cache: Dict[Tuple[int, int], Dict[Tuple[int, int], int]] = {}
        self._nearest_cache: Dict[Tuple[int, int], Tuple[int, int]] = {}
        self._degree_cache: Optional[Dict[Tuple[int, int], int]] = None
        self._dead_end_cache: Optional[Set[Tuple[int, int]]] = None

    def clear_cache(self) -> None:
        """Invalidate cached distance maps and topology metadata."""
        self._cache.clear()
        self._nearest_cache.clear()
        self._degree_cache = None
        self._dead_end_cache = None

    def _sync_board(self, board: MazeBoard) -> None:
        """Invalidate caches when board instance or zone layout changes."""
        if (
            board is not self._cached_board
            or board.layout_version != self._cached_version
        ):
            self._cached_board = board
            self._cached_version = board.layout_version
            self.clear_cache()

    def _resolve_open(
        self, board: MazeBoard, target_x: int, target_y: int
    ) -> Tuple[int, int]:
        """Snap arbitrary coordinates to the nearest walkable corridor tile."""
        self._sync_board(board)
        raw_key = (target_x, target_y)
        resolved = self._nearest_cache.get(raw_key)
        if resolved is None:
            resolved = board.find_nearest_safe_open(target_x, target_y)
            if len(self._nearest_cache) >= self.MAX_CACHE_ENTRIES * 2:
                self._nearest_cache.clear()
            self._nearest_cache[raw_key] = resolved
        return resolved

    def get_distance_map(
        self,
        board: MazeBoard,
        target_x: int,
        target_y: int,
    ) -> Dict[Tuple[int, int], int]:
        """Compute or retrieve cached shortest distance from all cells."""
        resolved = self._resolve_open(board, target_x, target_y)
        cached = self._cache.get(resolved)
        if cached is not None:
            return cached

        tx, ty = resolved
        queue: Deque[Tuple[int, int]] = deque([(tx, ty)])
        dist: Dict[Tuple[int, int], int] = {(tx, ty): 0}

        while queue:
            cx, cy = queue.popleft()
            next_dist = dist[(cx, cy)] + 1
            for d in CARDINAL:
                dx, dy = Direction.VECTORS[d]
                nx, ny = cx + dx, cy + dy
                if (
                    board.warp_active
                    and board.warp_row == cy
                    and (nx < 0 or nx >= board.width)
                ):
                    nx = nx % board.width
                if (
                    board.is_in_bounds(nx, ny)
                    and (nx, ny) not in dist
                    and board.can_move(nx, ny, Direction.OPPOSITES[d])
                ):
                    dist[(nx, ny)] = next_dist
                    queue.append((nx, ny))

        if len(self._cache) >= self.MAX_CACHE_ENTRIES:
            self._cache.clear()
        self._cache[resolved] = dist
        return dist

    def get_degree_map(self, board: MazeBoard) -> Dict[Tuple[int, int], int]:
        """Return cached number of open exits for each walkable cell."""
        self._sync_board(board)
        if self._degree_cache is not None:
            return self._degree_cache

        degrees: Dict[Tuple[int, int], int] = {}
        for y in range(board.height):
            for x in range(board.width):
                if board.is_wall(x, y):
                    continue
                deg = 0
                for d in CARDINAL:
                    if board.can_move(x, y, d):
                        deg += 1
                degrees[(x, y)] = deg
        self._degree_cache = degrees
        return degrees

    def get_dead_end_set(self, board: MazeBoard) -> Set[Tuple[int, int]]:
        """Identify cul-de-sac tiles via topological degree-1 pruning."""
        self._sync_board(board)
        if self._dead_end_cache is not None:
            return self._dead_end_cache

        degrees = dict(self.get_degree_map(board))
        queue: Deque[Tuple[int, int]] = deque(
            pos for pos, deg in degrees.items() if deg <= 1
        )
        dead_ends: Set[Tuple[int, int]] = set(queue)

        while queue:
            cx, cy = queue.popleft()
            for d in CARDINAL:
                if not board.can_move(cx, cy, d):
                    continue
                dx, dy = Direction.VECTORS[d]
                nb = (cx + dx, cy + dy)
                if nb in dead_ends or nb not in degrees:
                    continue
                degrees[nb] -= 1
                if degrees[nb] <= 1:
                    dead_ends.add(nb)
                    queue.append(nb)

        self._dead_end_cache = dead_ends
        return dead_ends

    def find_weighted_next_dir(
        self,
        board: MazeBoard,
        start: Tuple[int, int],
        goal: Tuple[int, int],
        forbidden_dir: str = Direction.NONE,
        penalties: Optional[Dict[Tuple[int, int], float]] = None,
        priority_order: Tuple[str, str, str, str] = CARDINAL,
    ) -> Tuple[str, List[Tuple[int, int]]]:
        """Find lowest-cost direction and path prefix via weighted A*."""
        self._sync_board(board)
        sx, sy = start
        gx, gy = self._resolve_open(board, goal[0], goal[1])

        valid_dirs = [
            d
            for d in priority_order
            if d != forbidden_dir and board.can_move(sx, sy, d)
        ]
        if (
            not valid_dirs
            and forbidden_dir != Direction.NONE
            and board.can_move(sx, sy, forbidden_dir)
        ):
            valid_dirs = [forbidden_dir]
        if not valid_dirs:
            return Direction.NONE, []
        if len(valid_dirs) == 1:
            dx, dy = Direction.VECTORS[valid_dirs[0]]
            return valid_dirs[0], [(sx + dx, sy + dy)]
        if (sx, sy) == (gx, gy):
            dx, dy = Direction.VECTORS[valid_dirs[0]]
            return valid_dirs[0], [(sx + dx, sy + dy)]

        pen = penalties or {}
        heap: List[Tuple[float, int, float, int, int, str]] = []
        g_scores: Dict[Tuple[int, int], float] = {(sx, sy): 0.0}
        parents: Dict[Tuple[int, int], Tuple[int, int]] = {}
        first_dirs: Dict[Tuple[int, int], str] = {}

        for tie_idx, d in enumerate(valid_dirs):
            dx, dy = Direction.VECTORS[d]
            nx, ny = sx + dx, sy + dy
            if (
                board.warp_active
                and board.warp_row == sy
                and (nx < 0 or nx >= board.width)
            ):
                nx = nx % board.width
            step_cost = max(0.25, 1.0 + pen.get((nx, ny), 0.0))
            dx_h = abs(nx - gx)
            if board.warp_active:
                dx_h = min(dx_h, board.width - dx_h)
            h_cost = float(dx_h + abs(ny - gy))
            g_scores[(nx, ny)] = step_cost
            parents[(nx, ny)] = (sx, sy)
            first_dirs[(nx, ny)] = d
            heapq.heappush(
                heap, (step_cost + h_cost, tie_idx, step_cost, nx, ny, d)
            )

        best_node: Tuple[int, int] = (sx, sy)
        best_h: int = 999999
        expansions: int = 0
        max_expansions: int = 1200
        reached_goal: bool = False

        while heap and expansions < max_expansions:
            _, _, g_val, cx, cy, f_dir = heapq.heappop(heap)
            if g_val > g_scores.get((cx, cy), 1e18) + 1e-9:
                continue
            expansions += 1

            dx_c = abs(cx - gx)
            if board.warp_active:
                dx_c = min(dx_c, board.width - dx_c)
            cur_h = dx_c + abs(cy - gy)
            if cur_h < best_h:
                best_h = cur_h
                best_node = (cx, cy)

            if (cx, cy) == (gx, gy):
                best_node = (cx, cy)
                reached_goal = True
                break

            for tie_idx, d in enumerate(priority_order):
                if not board.can_move(cx, cy, d):
                    continue
                dx, dy = Direction.VECTORS[d]
                nx, ny = cx + dx, cy + dy
                if (
                    board.warp_active
                    and board.warp_row == cy
                    and (nx < 0 or nx >= board.width)
                ):
                    nx = nx % board.width
                new_g = g_val + max(0.25, 1.0 + pen.get((nx, ny), 0.0))
                if new_g + 1e-9 < g_scores.get((nx, ny), 1e18):
                    g_scores[(nx, ny)] = new_g
                    parents[(nx, ny)] = (cx, cy)
                    first_dirs[(nx, ny)] = f_dir
                    dx_n = abs(nx - gx)
                    if board.warp_active:
                        dx_n = min(dx_n, board.width - dx_n)
                    h_cost = float(dx_n + abs(ny - gy))
                    heapq.heappush(
                        heap,
                        (new_g + h_cost, tie_idx, new_g, nx, ny, f_dir),
                    )

        if not reached_goal and best_node == (sx, sy):
            # Fallback to unweighted BFS distance map if A* cap hit early.
            dmap = self.get_distance_map(board, gx, gy)
            chosen_d = min(
                valid_dirs,
                key=lambda d: (
                    dmap.get(
                        (
                            sx + Direction.VECTORS[d][0],
                            sy + Direction.VECTORS[d][1],
                        ),
                        999999,
                    )
                    + pen.get(
                        (
                            sx + Direction.VECTORS[d][0],
                            sy + Direction.VECTORS[d][1],
                        ),
                        0.0,
                    )
                ),
            )
            dx, dy = Direction.VECTORS[chosen_d]
            return chosen_d, [(sx + dx, sy + dy)]

        chosen_dir = first_dirs.get(best_node, valid_dirs[0])
        path: List[Tuple[int, int]] = []
        cur = best_node
        while cur in parents and cur != (sx, sy):
            path.append(cur)
            cur = parents[cur]
        path.reverse()
        return chosen_dir, path[:24]
