"""Breadth-First Search pathfinding algorithm with per-board caching."""

from collections import deque
from typing import Deque, Dict, Optional, Tuple

from ...d2_classes import Direction
from .m1_maze_board import CARDINAL, MazeBoard


class Bfs:
    """Provides cached shortest-path distance maps across maze corridors."""

    MAX_CACHE_ENTRIES: int = 128

    def __init__(self) -> None:
        """Initialize empty distance-map cache."""
        self._cached_board: Optional[MazeBoard] = None
        self._cache: Dict[Tuple[int, int], Dict[Tuple[int, int], int]] = {}
        self._nearest_cache: Dict[Tuple[int, int], Tuple[int, int]] = {}

    def clear_cache(self) -> None:
        """Invalidate cached distance maps."""
        self._cache.clear()
        self._nearest_cache.clear()

    def get_distance_map(
        self,
        board: MazeBoard,
        target_x: int,
        target_y: int,
    ) -> Dict[Tuple[int, int], int]:
        """Compute or retrieve cached shortest distance from all cells."""
        if board is not self._cached_board:
            self._cached_board = board
            self.clear_cache()

        raw_key = (target_x, target_y)
        resolved = self._nearest_cache.get(raw_key)
        if resolved is None:
            resolved = board.find_nearest_open(target_x, target_y)
            if len(self._nearest_cache) >= self.MAX_CACHE_ENTRIES * 2:
                self._nearest_cache.clear()
            self._nearest_cache[raw_key] = resolved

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
