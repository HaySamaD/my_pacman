"""Base movement controller with cornering forgiveness and warp tunnels."""

from typing import Tuple

from ...d2_classes import Direction, Position
from .m1_maze_board import MazeBoard


class MovementController:
    """Manages pixel coordinates, cornering, warp wrapping, and movement."""

    def __init__(
        self,
        position: Position,
        direction: str,
        tile_size: int = 40,
        speed: int = 2,
    ) -> None:
        """Initialize movement state and pixel positions."""
        self.position: Position = position
        self.current_direction: str = direction
        self.next_direction: str = direction
        self.tile_size: int = max(4, tile_size)
        self.speed: int = max(1, speed)
        self.speed_multiplier: float = 1.0
        self.corner_tolerance_ratio: float = 0.0
        self.just_warped: bool = False
        self.pixel_x: float = float(position.x * self.tile_size)
        self.pixel_y: float = float(position.y * self.tile_size)
        self.anim_frame: int = 0
        self.anim_counter: int = 0

    def get_grid_coords(self) -> Tuple[int, int]:
        """Return rounded grid coordinates from current pixel position."""
        return (
            int(round(self.pixel_x / self.tile_size)),
            int(round(self.pixel_y / self.tile_size)),
        )

    def set_grid_pos(self, gx: int, gy: int) -> None:
        """Snap both grid and pixel coordinates to a specific tile."""
        self.position.x = gx
        self.position.y = gy
        self.pixel_x = float(gx * self.tile_size)
        self.pixel_y = float(gy * self.tile_size)

    def rescale_tile_size(self, new_tile_size: int, new_speed: int) -> None:
        """Rescale pixel coordinates proportionally when tile_size changes."""
        new_ts = max(4, new_tile_size)
        if new_ts != self.tile_size:
            ratio = new_ts / float(self.tile_size)
            self.pixel_x *= ratio
            self.pixel_y *= ratio
            self.tile_size = new_ts
        self.speed = max(1, new_speed)
        self.position.x, self.position.y = self.get_grid_coords()

    def is_near_center(self, tol: float | None = None) -> bool:
        """Return True when entity is aligned near its current tile center."""
        gx, gy = self.get_grid_coords()
        limit = float(self.speed) if tol is None else tol
        return (
            abs(self.pixel_x - gx * self.tile_size) <= limit
            and abs(self.pixel_y - gy * self.tile_size) <= limit
        )

    def _advance_substep(self, board: MazeBoard, step: float) -> bool:
        """Move by a small step <= 1.0 px with cornering & warp support."""
        gx, gy = self.get_grid_coords()
        gx = max(0, min(board.width - 1, gx))
        gy = max(0, min(board.height - 1, gy))
        tx: float = float(gx * self.tile_size)
        ty: float = float(gy * self.tile_size)
        opp: str = Direction.OPPOSITES[self.current_direction]

        turn_tol = max(1.0, step + 0.25)
        if self.corner_tolerance_ratio > 0.0:
            turn_tol = max(
                turn_tol, self.tile_size * self.corner_tolerance_ratio
            )

        if (
            self.next_direction != Direction.NONE
            and self.next_direction == opp
            and board.can_move(gx, gy, self.next_direction)
        ):
            self.current_direction = self.next_direction
        elif (
            self.next_direction != self.current_direction
            and self.next_direction != Direction.NONE
            and self.is_near_center(tol=turn_tol)
            and board.can_move(gx, gy, self.next_direction)
        ):
            self.pixel_x, self.pixel_y = tx, ty
            self.current_direction = self.next_direction

        dx, dy = Direction.VECTORS[self.current_direction]
        past_center: bool = (
            dx * (self.pixel_x - tx) + dy * (self.pixel_y - ty) >= 0
        )
        can_go: bool = (
            not past_center
            or board.can_move(gx, gy, self.current_direction)
        )
        if self.current_direction != Direction.NONE and can_go:
            self.pixel_x += dx * step
            self.pixel_y += dy * step
            if (
                board.warp_active
                and board.warp_row is not None
                and gy == board.warp_row
            ):
                if self.pixel_x < -0.5 * self.tile_size:
                    self.pixel_x += board.width * self.tile_size
                    self.just_warped = True
                elif self.pixel_x > (board.width - 0.5) * self.tile_size:
                    self.pixel_x -= board.width * self.tile_size
                    self.just_warped = True
            return True

        self.pixel_x, self.pixel_y = tx, ty
        self.current_direction = Direction.NONE
        return False

    def advance_position(self, board: MazeBoard) -> None:
        """Move entity smoothly using sub-steps so high speed stays safe."""
        remaining = max(0.0, float(self.speed) * self.speed_multiplier)
        moved = False
        while remaining > 1e-6:
            step = min(1.0, remaining)
            if self._advance_substep(board, step):
                moved = True
            else:
                break
            remaining -= step

        if moved:
            self.anim_counter += 1
            if self.anim_counter % 6 == 0:
                self.anim_frame = (self.anim_frame + 1) % 4

        gx, gy = self.get_grid_coords()
        self.position.x = max(0, min(board.width - 1, gx))
        self.position.y = max(0, min(board.height - 1, gy))
