"""High-performance Pygame renderer with pre-baked maze and resize reflow."""

import math
from typing import Dict, List, Optional, Tuple

import pygame

from ...d1_helpers import Rgb, resolve_asset_path
from ...d2_classes import Direction, TileType
from .m1_maze_board import CARDINAL, MazeBoard
from .m4_player import PlayerController
from .m5_ghost import GhostController


class FloatingPopup:
    """Short-lived floating score or status popup in playfield space."""

    def __init__(
        self,
        text: str,
        x: float,
        y: float,
        color: Tuple[int, int, int],
        ttl: float = 0.85,
    ) -> None:
        self.text: str = text
        self.x: float = x
        self.y: float = y
        self.color: Tuple[int, int, int] = color
        self.ttl: float = ttl
        self.max_ttl: float = ttl


class Renderer:
    """Renders pre-baked maze walls, cached dots, entities, and FX."""

    def __init__(
        self,
        screen: pygame.Surface,
        board: MazeBoard,
        tile_size: int = 40,
    ) -> None:
        """Load base textures, compute layout, and pre-bake playfield."""
        self.screen: pygame.Surface = screen
        self.board: MazeBoard = board
        self.screen_w: int = screen.get_width()
        self.screen_h: int = screen.get_height()
        self.hud_height: int = max(56, int(self.screen_h * 0.065))
        self.tile_size: int = tile_size
        self.offset_x: int = 0
        self.offset_y: int = 0

        self._raw_tile_imgs: Dict[int, pygame.Surface] = {
            TileType.PACGUM: self.load_img("pacgum's", "pacgum.png"),
            TileType.SUPER_PACGUM: self.load_img(
                "pacgum's", "super_pacgum.png"
            ),
        }
        self._raw_img_eyes: pygame.Surface = self.load_img(
            "ghost", "dead_eyes", "ghost_dead_eyes.png"
        )
        self._raw_player_sprites: Dict[str, List[pygame.Surface]] = (
            self.load_player_sprites()
        )
        self._raw_ghost_sprites: Dict[str, Dict[str, List[pygame.Surface]]] = (
            self.load_ghost_sprites()
        )

        self._scaled_cache: Dict[
            int,
            Tuple[
                Dict[int, pygame.Surface],
                pygame.Surface,
                Dict[str, List[pygame.Surface]],
                Dict[str, Dict[str, List[pygame.Surface]]],
            ],
        ] = {}
        self.tile_imgs: Dict[int, pygame.Surface] = self._raw_tile_imgs
        self.img_eyes: pygame.Surface = self._raw_img_eyes
        self.player_sprites: Dict[str, List[pygame.Surface]] = (
            self._raw_player_sprites
        )
        self.ghost_sprites: Dict[str, Dict[str, List[pygame.Surface]]] = (
            self._raw_ghost_sprites
        )

        self.maze_surface: pygame.Surface = self._create_surface(
            self.screen_w, self.screen_h
        )
        self.playfield_surface: pygame.Surface = self._create_surface(
            self.screen_w, self.screen_h
        )
        self._popup_font: pygame.font.Font = pygame.font.Font(
            None, max(20, int(self.screen_h * 0.024))
        )
        self._banner_font: pygame.font.Font = pygame.font.Font(
            None, max(36, int(self.screen_h * 0.05))
        )
        self._popup_cache: Dict[
            Tuple[str, Tuple[int, int, int]], pygame.Surface
        ] = {}
        self._popups: List[FloatingPopup] = []
        self._flash_color: Optional[Tuple[int, int, int]] = None
        self._flash_timer: float = 0.0
        self._banner_text: str = ""
        self._banner_color: Tuple[int, int, int] = Rgb.GOLD
        self._banner_timer: float = 0.0
        self._pulse_clock: float = 0.0

        self.set_board(board)

    def _create_surface(self, width: int, height: int) -> pygame.Surface:
        """Create an opaque display-compatible surface."""
        surf = pygame.Surface((width, height))
        if pygame.display.get_surface() is not None:
            return surf.convert()
        return surf

    def load_img(self, *parts: str) -> pygame.Surface:
        """Load an image file safely with alpha transparency."""
        path = resolve_asset_path(*parts)
        img = pygame.image.load(path)
        if pygame.display.get_surface() is not None:
            return img.convert_alpha()
        return img

    def on_resize(self, screen: pygame.Surface) -> None:
        """Reflow layout, scale sprites, and re-bake current board state."""
        self.screen = screen
        self.screen_w = screen.get_width()
        self.screen_h = screen.get_height()
        self.hud_height = max(56, int(self.screen_h * 0.065))
        self.maze_surface = self._create_surface(self.screen_w, self.screen_h)
        self.playfield_surface = self._create_surface(
            self.screen_w, self.screen_h
        )
        self._popup_font = pygame.font.Font(
            None, max(20, int(self.screen_h * 0.024))
        )
        self._banner_font = pygame.font.Font(
            None, max(36, int(self.screen_h * 0.05))
        )
        self._popup_cache.clear()
        self._apply_layout_and_bake(clear_fx=False)

    def compute_tile_size(self, board: MazeBoard) -> int:
        """Compute largest even tile size (<= 40) fitting below the HUD."""
        pad_x = max(16, int(self.screen_w * 0.02))
        pad_y = max(16, int(self.screen_h * 0.02))
        avail_w = max(64, self.screen_w - pad_x)
        avail_h = max(64, self.screen_h - self.hud_height - pad_y)
        ts = min(
            40,
            avail_w // max(1, board.width),
            avail_h // max(1, board.height),
        )
        ts = max(12, ts - (ts % 2))
        return ts

    def _apply_tile_scale(self, ts: int) -> None:
        """Retrieve or build cached sprites scaled to tile_size."""
        self.tile_size = ts
        if ts == 40:
            self.tile_imgs = self._raw_tile_imgs
            self.img_eyes = self._raw_img_eyes
            self.player_sprites = self._raw_player_sprites
            self.ghost_sprites = self._raw_ghost_sprites
            return

        cached = self._scaled_cache.get(ts)
        if cached is None:
            size = (ts, ts)
            s_tiles = {
                k: pygame.transform.smoothscale(v, size)
                for k, v in self._raw_tile_imgs.items()
            }
            s_eyes = pygame.transform.smoothscale(self._raw_img_eyes, size)
            s_player: Dict[str, List[pygame.Surface]] = {}
            for d, frames in self._raw_player_sprites.items():
                if d == Direction.NONE:
                    continue
                s_player[d] = [
                    pygame.transform.smoothscale(f, size) for f in frames
                ]
            s_player[Direction.NONE] = s_player[Direction.RIGHT]

            s_ghosts: Dict[str, Dict[str, List[pygame.Surface]]] = {}
            for gname, dmap in self._raw_ghost_sprites.items():
                s_ghosts[gname] = {
                    dk: [pygame.transform.smoothscale(f, size) for f in flist]
                    for dk, flist in dmap.items()
                }
            cached = (s_tiles, s_eyes, s_player, s_ghosts)
            self._scaled_cache[ts] = cached

        (
            self.tile_imgs,
            self.img_eyes,
            self.player_sprites,
            self.ghost_sprites,
        ) = cached

    def _apply_layout_and_bake(self, clear_fx: bool) -> None:
        """Recompute tile_size, centering offsets, and bake surfaces."""
        ts = self.compute_tile_size(self.board)
        self._apply_tile_scale(ts)
        maze_w: int = self.board.width * ts
        maze_h: int = self.board.height * ts
        self.offset_x = max(0, (self.screen_w - maze_w) // 2)
        avail_h: int = self.screen_h - self.hud_height
        self.offset_y = max(
            self.hud_height, self.hud_height + (avail_h - maze_h) // 2
        )
        if clear_fx:
            self._popups.clear()
        self.bake_walls()
        self.bake_pacgums()

    def set_board(self, board: MazeBoard) -> None:
        """Update active maze board, scale sprites, and pre-bake playfield."""
        self.board = board
        self._apply_layout_and_bake(clear_fx=True)

    def fill_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        color: Tuple[int, int, int],
        target: Optional[pygame.Surface] = None,
    ) -> None:
        """Fill rectangular region using fast C-level Pygame rect draw."""
        surf = target if target is not None else self.maze_surface
        pygame.draw.rect(surf, color, pygame.Rect(x, y, w, h))

    def bake_walls(self) -> None:
        """Pre-render maze background and walls once per level."""
        self.maze_surface.fill(Rgb.BLACK)
        ts: int = self.tile_size
        th: int = max(2, ts // 18)

        maze_rect = pygame.Rect(
            self.offset_x - 3,
            self.offset_y - 3,
            self.board.width * ts + 6,
            self.board.height * ts + 6,
        )
        pygame.draw.rect(
            self.maze_surface,
            Rgb.BORDER_BLUE,
            maze_rect,
            width=2,
            border_radius=4,
        )

        for y in range(self.board.height):
            row = self.board.raw_maze[y]
            py: int = self.offset_y + y * ts
            for x in range(self.board.width):
                val: int = row[x]
                if val == 0:
                    continue
                px: int = self.offset_x + x * ts
                if (val & 0xF) == 15:
                    pygame.draw.rect(
                        self.maze_surface, Rgb.BLOCK_BLUE, (px, py, ts, ts)
                    )
                if val & 1:
                    pygame.draw.rect(
                        self.maze_surface, Rgb.WALL_BLUE, (px, py, ts, th)
                    )
                if val & 2:
                    pygame.draw.rect(
                        self.maze_surface,
                        Rgb.WALL_BLUE,
                        (px + ts - th, py, th, ts),
                    )
                if val & 4:
                    pygame.draw.rect(
                        self.maze_surface,
                        Rgb.WALL_BLUE,
                        (px, py + ts - th, ts, th),
                    )
                if val & 8:
                    pygame.draw.rect(
                        self.maze_surface, Rgb.WALL_BLUE, (px, py, th, ts)
                    )

    def bake_pacgums(self) -> None:
        """Copy static walls and pre-bake remaining pacgums onto playfield."""
        self.playfield_surface.blit(self.maze_surface, (0, 0))
        ts: int = self.tile_size
        pacgum_img = self.tile_imgs[TileType.PACGUM]
        for y in range(self.board.height):
            row = self.board.grid[y]
            py = self.offset_y + y * ts
            for x in range(self.board.width):
                if row[x] == TileType.PACGUM:
                    self.playfield_surface.blit(
                        pacgum_img, (self.offset_x + x * ts, py)
                    )

    def erase_pacgum(self, gx: int, gy: int) -> None:
        """Erase a consumed pacgum in O(1) while preserving adjacent walls."""
        ts = self.tile_size
        rect = pygame.Rect(
            self.offset_x + gx * ts, self.offset_y + gy * ts, ts, ts
        )
        self.playfield_surface.blit(self.maze_surface, rect.topleft, area=rect)

    def add_popup(
        self,
        text: str,
        gx: int,
        gy: int,
        color: Tuple[int, int, int] = Rgb.GOLD,
        ttl: float = 0.85,
    ) -> None:
        """Spawn a floating score or status popup at grid coordinates."""
        px = self.offset_x + (gx + 0.5) * self.tile_size
        py = self.offset_y + gy * self.tile_size
        self._popups.append(FloatingPopup(text, px, py, color, ttl))

    def trigger_flash(
        self, color: Tuple[int, int, int], duration: float = 0.22
    ) -> None:
        """Trigger a subtle short screen border/tint pulse."""
        self._flash_color = color
        self._flash_timer = duration

    def trigger_banner(
        self, text: str, color: Tuple[int, int, int], duration: float = 1.1
    ) -> None:
        """Display a non-blocking arcade status banner briefly."""
        self._banner_text = text
        self._banner_color = color
        self._banner_timer = duration

    def update_effects(self, dt: float) -> None:
        """Advance popup animations, flash timers, and pulse clock."""
        self._pulse_clock += dt
        if self._flash_timer > 0.0:
            self._flash_timer = max(0.0, self._flash_timer - dt)
        if self._banner_timer > 0.0:
            self._banner_timer = max(0.0, self._banner_timer - dt)

        alive: List[FloatingPopup] = []
        for popup in self._popups:
            popup.ttl -= dt
            if popup.ttl > 0.0:
                popup.y -= 28.0 * dt
                alive.append(popup)
        self._popups = alive

    def load_player_sprites(self) -> Dict[str, List[pygame.Surface]]:
        """Load Pac-Man animation frames for each movement direction."""
        sprites: Dict[str, List[pygame.Surface]] = {}
        for d in CARDINAL:
            low: str = d.lower()
            frames: List[pygame.Surface] = [
                self.load_img("pacman", f"pacman_{low}_{state}.png")
                for state in ("closed", "half", "open")
            ]
            sprites[d] = [frames[0], frames[1], frames[2], frames[1]]
        sprites[Direction.NONE] = sprites[Direction.RIGHT]
        return sprites

    def load_ghost_sprites(
        self,
    ) -> Dict[str, Dict[str, List[pygame.Surface]]]:
        """Load animation frames for ghosts and frightened states."""
        sprites: Dict[str, Dict[str, List[pygame.Surface]]] = {}
        for name in ("blinky", "pinky", "inky", "clyde"):
            sprites[name] = {
                d: [
                    self.load_img("ghost", name, f"ghost_{name}_{d}_f{i}.png")
                    for i in (0, 1)
                ]
                for d in ("right", "left", "up", "down")
            }
        sprites["frightened"] = {
            col: [
                self.load_img(
                    "ghost", "frightened", f"ghost_frightened_{col}_f{i}.png"
                )
                for i in (0, 1)
            ]
            for col in ("blue", "white")
        }
        return sprites

    def get_ghost_sprite(self, ghost: GhostController) -> pygame.Surface:
        """Select the appropriate animation frame for a ghost."""
        if ghost.is_eaten:
            return self.img_eyes
        f_idx: int = (ghost.anim_frame // 2) % 2
        if ghost.data.is_edible:
            flash: bool = (
                ghost.frightened_timer < 120
                and (ghost.frightened_timer // 12) % 2 == 1
            )
            col: str = "white" if flash else "blue"
            return self.ghost_sprites["frightened"][col][f_idx]
        g_dir: str = (
            "up"
            if ghost.current_direction == Direction.NONE
            else ghost.current_direction.lower()
        )
        return self.ghost_sprites[ghost.data.ghost_type][g_dir][f_idx]

    def _get_popup_surf(
        self, text: str, color: Tuple[int, int, int]
    ) -> pygame.Surface:
        """Retrieve or render cached popup text surface."""
        key = (text, color)
        surf = self._popup_cache.get(key)
        if surf is None:
            if len(self._popup_cache) > 64:
                self._popup_cache.clear()
            surf = self._popup_font.render(text, True, color)
            self._popup_cache[key] = surf
        return surf

    def render_all(
        self,
        player: PlayerController,
        ghosts: List[GhostController],
        invincible: bool = False,
    ) -> None:
        """Blit pre-baked playfield, super-pacgums, entities, and FX."""
        self.screen.blit(self.playfield_surface, (0, 0))
        ts: int = self.tile_size

        super_img = self.tile_imgs[TileType.SUPER_PACGUM]
        pulse_on = math.sin(self._pulse_clock * 7.0) > -0.45
        if pulse_on:
            for sx, sy in self.board.super_pacgums:
                self.screen.blit(
                    super_img,
                    (self.offset_x + sx * ts, self.offset_y + sy * ts),
                )

        px_screen = self.offset_x + int(player.pixel_x)
        py_screen = self.offset_y + int(player.pixel_y)

        if invincible:
            cx = px_screen + ts // 2
            cy = py_screen + ts // 2
            radius = max(8, int(ts * 0.56))
            pygame.draw.circle(
                self.screen, Rgb.CYAN, (cx, cy), radius, width=2
            )

        p_dir: str = (
            player.next_direction
            if player.data.direction == Direction.NONE
            else player.data.direction
        )
        p_sprite: pygame.Surface = self.player_sprites[p_dir][
            player.anim_frame % 4
        ]
        self.screen.blit(p_sprite, (px_screen, py_screen))

        for ghost in ghosts:
            self.screen.blit(
                self.get_ghost_sprite(ghost),
                (
                    self.offset_x + int(ghost.pixel_x),
                    self.offset_y + int(ghost.pixel_y),
                ),
            )

        for popup in self._popups:
            psurf = self._get_popup_surf(popup.text, popup.color)
            self.screen.blit(
                psurf,
                (int(popup.x - psurf.get_width() // 2), int(popup.y)),
            )

        if self._flash_timer > 0.0 and self._flash_color is not None:
            maze_rect = pygame.Rect(
                self.offset_x - 3,
                self.offset_y - 3,
                self.board.width * ts + 6,
                self.board.height * ts + 6,
            )
            pygame.draw.rect(
                self.screen,
                self._flash_color,
                maze_rect,
                width=4,
                border_radius=4,
            )

        if self._banner_timer > 0.0 and self._banner_text:
            bsurf = self._banner_font.render(
                self._banner_text, True, self._banner_color
            )
            bx = (self.screen_w - bsurf.get_width()) // 2
            by = self.offset_y + max(10, (self.board.height * ts) // 2 - 24)
            pad = 14
            bg_rect = pygame.Rect(
                bx - pad,
                by - 8,
                bsurf.get_width() + pad * 2,
                bsurf.get_height() + 16,
            )
            pygame.draw.rect(
                self.screen, Rgb.PANEL_BG, bg_rect, border_radius=8
            )
            pygame.draw.rect(
                self.screen,
                self._banner_color,
                bg_rect,
                width=2,
                border_radius=8,
            )
            self.screen.blit(bsurf, (bx, by))
