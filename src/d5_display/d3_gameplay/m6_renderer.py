"""High-performance Pygame renderer with pre-baked sprites & 24-angle cache."""

import math
from typing import Dict, List, Optional, Tuple

import pygame

from ...d1_helpers import Rgb, resolve_asset_path
from ...d2_classes import Direction, TileType
from .m1_maze_board import MazeBoard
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


class _ScaledSpritePack:
    """Holds all pre-scaled, pre-rotated sprite arrays for one tile_size."""

    def __init__(
        self,
        pacgum_frames: List[pygame.Surface],
        super_frames: List[pygame.Surface],
        key_frames: List[pygame.Surface],
        door_frames: List[pygame.Surface],
        warp_left_frames: List[pygame.Surface],
        warp_right_frames: List[pygame.Surface],
        img_eyes: pygame.Surface,
        player_rot_frames: List[List[pygame.Surface]],
        dash_trail_frames: List[pygame.Surface],
        invinc_ring: pygame.Surface,
        dash_ring: pygame.Surface,
        slow_ring: pygame.Surface,
        shield_ring: pygame.Surface,
        freeze_ring: pygame.Surface,
        powerup_imgs: Dict[int, pygame.Surface],
        ghost_sprites: Dict[str, Dict[str, List[pygame.Surface]]],
    ) -> None:
        self.pacgum_frames = pacgum_frames
        self.super_frames = super_frames
        self.key_frames = key_frames
        self.door_frames = door_frames
        self.warp_left_frames = warp_left_frames
        self.warp_right_frames = warp_right_frames
        self.img_eyes = img_eyes
        self.player_rot_frames = player_rot_frames
        self.dash_trail_frames = dash_trail_frames
        self.invinc_ring = invinc_ring
        self.dash_ring = dash_ring
        self.slow_ring = slow_ring
        self.shield_ring = shield_ring
        self.freeze_ring = freeze_ring
        self.powerup_imgs = powerup_imgs
        self.ghost_sprites = ghost_sprites


class Renderer:
    """Renders pre-baked maze walls, cached sprite animations, and FX."""

    ANGLE_STEP: int = 15
    NUM_ANGLES: int = 24  # 360 / 15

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
        self.hud_height: int = max(68, int(self.screen_h * 0.082))
        self.footer_height: int = max(24, int(self.screen_h * 0.032))
        self.tile_size: int = tile_size
        self.offset_x: int = 0
        self.offset_y: int = 0

        self._raw_pacgum_frames: List[pygame.Surface] = [
            self.load_img("pacgum's", f"pacgum_f{i}.png") for i in range(4)
        ]
        self._raw_super_frames: List[pygame.Surface] = [
            self.load_img("pacgum's", f"super_pacgum_f{i}.png")
            for i in range(8)
        ]
        self._raw_key_frames: List[pygame.Surface] = [
            self.load_img("items", f"key_f{i}.png") for i in range(6)
        ]
        self._raw_door_frames: List[pygame.Surface] = [
            self.load_img("items", f"escape_door_f{i}.png") for i in range(8)
        ]
        self._raw_warp_frames: List[pygame.Surface] = [
            self.load_img("items", f"warp_portal_f{i}.png") for i in range(6)
        ]
        self._raw_img_eyes: pygame.Surface = self.load_img(
            "ghost", "dead_eyes", "ghost_dead_eyes.png"
        )
        self._raw_player_right: List[pygame.Surface] = (
            self._load_player_right_frames()
        )
        self._raw_ghost_sprites: Dict[str, Dict[str, List[pygame.Surface]]] = (
            self.load_ghost_sprites()
        )

        self._scaled_cache: Dict[int, _ScaledSpritePack] = {}
        self._pack: Optional[_ScaledSpritePack] = None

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
        self._footer_font: pygame.font.Font = pygame.font.Font(
            None, max(16, int(self.screen_h * 0.021))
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
        self._warn_surf: Optional[pygame.Surface] = None
        self._warn_cache_key: Optional[
            Tuple[int, int, int, int, int, int, int, bool, bool]
        ] = None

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

    def _load_player_right_frames(self) -> List[pygame.Surface]:
        """Load base right-facing Pac-Man frames for angular rotation."""
        frames = [
            self.load_img("pacman", f"pacman_right_{state}.png")
            for state in ("closed", "half", "open")
        ]
        return [frames[0], frames[1], frames[2], frames[1]]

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

    def on_resize(self, screen: pygame.Surface) -> None:
        """Reflow layout, scale sprites, and re-bake current board state."""
        self.screen = screen
        self.screen_w = screen.get_width()
        self.screen_h = screen.get_height()
        self.hud_height = max(68, int(self.screen_h * 0.082))
        self.footer_height = max(24, int(self.screen_h * 0.032))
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
        self._footer_font = pygame.font.Font(
            None, max(16, int(self.screen_h * 0.021))
        )
        self._popup_cache.clear()
        self._apply_layout_and_bake(clear_fx=False)

    def compute_tile_size(self, board: MazeBoard) -> int:
        """Compute largest even tile size fitting between HUD & footer."""
        pad_x = max(16, int(self.screen_w * 0.02))
        pad_y = max(14, int(self.screen_h * 0.018))
        avail_w = max(64, self.screen_w - pad_x)
        avail_h = max(
            64,
            self.screen_h - self.hud_height - self.footer_height - pad_y,
        )
        ts = min(
            40,
            avail_w // max(1, board.width),
            avail_h // max(1, board.height),
        )
        ts = max(12, ts - (ts % 2))
        return ts

    def _build_rotated_player_table(
        self, ts: int
    ) -> List[List[pygame.Surface]]:
        """Pre-bake 24 angles x 4 chomp frames into exact (ts, ts) surfaces."""
        base_scaled = [
            pygame.transform.smoothscale(f, (ts, ts))
            for f in self._raw_player_right
        ]
        table: List[List[pygame.Surface]] = []
        for a_idx in range(self.NUM_ANGLES):
            angle = float(a_idx * self.ANGLE_STEP)
            row: List[pygame.Surface] = []
            for base in base_scaled:
                rot = pygame.transform.rotate(base, angle)
                canvas = pygame.Surface((ts, ts), pygame.SRCALPHA)
                rx = (ts - rot.get_width()) // 2
                ry = (ts - rot.get_height()) // 2
                canvas.blit(rot, (rx, ry))
                row.append(canvas)
            table.append(row)
        return table

    def _build_ring_surface(
        self, ts: int, color: Tuple[int, int, int, int], width: int = 2
    ) -> pygame.Surface:
        """Pre-bake an alpha ring overlay of size (ts, ts)."""
        surf = pygame.Surface((ts, ts), pygame.SRCALPHA)
        r = max(4, ts // 2 - 1)
        pygame.draw.circle(surf, color, (ts // 2, ts // 2), r, width=width)
        return surf

    def _build_scaled_pack(self, ts: int) -> _ScaledSpritePack:
        """Pre-scale and cache all sprite animations for tile_size ts."""
        size = (ts, ts)

        def scale_list(src: List[pygame.Surface]) -> List[pygame.Surface]:
            return [
                f if f.get_size() == size else pygame.transform.smoothscale(
                    f, size
                )
                for f in src
            ]

        pac_frames = scale_list(self._raw_pacgum_frames)
        sup_frames = scale_list(self._raw_super_frames)
        key_frames = scale_list(self._raw_key_frames)
        door_frames = scale_list(self._raw_door_frames)
        warp_l = scale_list(self._raw_warp_frames)
        warp_r = [pygame.transform.flip(f, True, False) for f in warp_l]
        s_eyes = (
            self._raw_img_eyes
            if self._raw_img_eyes.get_size() == size
            else pygame.transform.smoothscale(self._raw_img_eyes, size)
        )
        rot_table = self._build_rotated_player_table(ts)

        dash_trail: List[pygame.Surface] = []
        for idx in range(6):
            alpha = 40 + idx * 24
            r = max(3, int(ts * (0.20 + idx * 0.035)))
            ds = pygame.Surface(size, pygame.SRCALPHA)
            pygame.draw.circle(
                ds, (72, 219, 251, alpha), (ts // 2, ts // 2), r
            )
            dash_trail.append(ds)

        invinc_ring = self._build_ring_surface(ts, (72, 219, 251, 225), 2)
        dash_ring = self._build_ring_surface(ts, (255, 215, 0, 235), 2)
        slow_ring = self._build_ring_surface(ts, (110, 235, 255, 195), 2)
        shield_ring = self._build_ring_surface(ts, (72, 240, 220, 245), 3)
        freeze_ring = self._build_ring_surface(ts, (130, 210, 255, 220), 3)
        powerup_imgs = self._build_powerup_surfaces(ts)

        s_ghosts: Dict[str, Dict[str, List[pygame.Surface]]] = {}
        for gname, dmap in self._raw_ghost_sprites.items():
            s_ghosts[gname] = {
                dk: scale_list(flist) for dk, flist in dmap.items()
            }

        return _ScaledSpritePack(
            pacgum_frames=pac_frames,
            super_frames=sup_frames,
            key_frames=key_frames,
            door_frames=door_frames,
            warp_left_frames=warp_l,
            warp_right_frames=warp_r,
            img_eyes=s_eyes,
            player_rot_frames=rot_table,
            dash_trail_frames=dash_trail,
            invinc_ring=invinc_ring,
            dash_ring=dash_ring,
            slow_ring=slow_ring,
            shield_ring=shield_ring,
            freeze_ring=freeze_ring,
            powerup_imgs=powerup_imgs,
            ghost_sprites=s_ghosts,
        )

    def _build_powerup_surfaces(self, ts: int) -> Dict[int, pygame.Surface]:
        """Pre-bake crisp Shield, Freeze, and Magnet pickup orbs."""
        cx = cy = ts // 2
        r = max(5, int(ts * 0.36))
        imgs: Dict[int, pygame.Surface] = {}

        # Shield Orb (Cyan/Gold armor emblem)
        s_sh = pygame.Surface((ts, ts), pygame.SRCALPHA)
        pygame.draw.circle(s_sh, (72, 219, 251, 70), (cx, cy), r + 3)
        pygame.draw.circle(s_sh, (22, 54, 78, 240), (cx, cy), r)
        pygame.draw.circle(s_sh, (72, 240, 220, 255), (cx, cy), r, width=2)
        pygame.draw.circle(s_sh, (255, 215, 0, 255), (cx, cy), max(3, r // 2))
        imgs[TileType.POWER_SHIELD] = s_sh

        # Freeze Orb (Icy Blue diamond)
        s_fr = pygame.Surface((ts, ts), pygame.SRCALPHA)
        pygame.draw.circle(s_fr, (130, 210, 255, 70), (cx, cy), r + 3)
        pts = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
        pygame.draw.polygon(s_fr, (40, 140, 230, 240), pts)
        pygame.draw.polygon(s_fr, (210, 245, 255, 255), pts, width=2)
        imgs[TileType.POWER_FREEZE] = s_fr

        # Magnet Orb (Pink/Gold ring)
        s_mg = pygame.Surface((ts, ts), pygame.SRCALPHA)
        pygame.draw.circle(s_mg, (255, 130, 210, 70), (cx, cy), r + 3)
        pygame.draw.circle(s_mg, (255, 100, 190, 240), (cx, cy), r, width=3)
        pygame.draw.circle(s_mg, (255, 215, 0, 255), (cx, cy), max(2, r // 3))
        imgs[TileType.POWER_MAGNET] = s_mg
        return imgs

    def _apply_tile_scale(self, ts: int) -> None:
        """Retrieve or build cached sprite pack for tile_size."""
        self.tile_size = ts
        pack = self._scaled_cache.get(ts)
        if pack is None:
            pack = self._build_scaled_pack(ts)
            self._scaled_cache[ts] = pack
        self._pack = pack

    def _apply_layout_and_bake(self, clear_fx: bool) -> None:
        """Recompute tile_size, centering offsets, and bake surfaces."""
        ts = self.compute_tile_size(self.board)
        self._apply_tile_scale(ts)
        maze_w: int = self.board.width * ts
        maze_h: int = self.board.height * ts
        self.offset_x = max(0, (self.screen_w - maze_w) // 2)
        avail_h: int = self.screen_h - self.hud_height - self.footer_height
        self.offset_y = max(
            self.hud_height, self.hud_height + (avail_h - maze_h) // 2
        )
        if clear_fx:
            self._popups.clear()
        self._warn_cache_key = None
        self.bake_walls()
        self.bake_pacgums()

    def set_board(self, board: MazeBoard) -> None:
        """Update active maze board, scale sprites, and pre-bake playfield."""
        self.board = board
        self._apply_layout_and_bake(clear_fx=True)

    def refresh_zone_surfaces(self) -> None:
        """Re-bake static maze walls and pacgums after zone collapse."""
        self._warn_cache_key = None
        self.bake_walls()
        self.bake_pacgums()

    def bake_walls(self) -> None:
        """Pre-render maze background, walls, storm tiles, and footer."""
        self.maze_surface.fill(Rgb.BLACK)
        ts: int = self.tile_size
        th: int = max(2, ts // 18)

        maze_rect = pygame.Rect(
            self.offset_x - 4,
            self.offset_y - 4,
            self.board.width * ts + 8,
            self.board.height * ts + 8,
        )
        pygame.draw.rect(
            self.maze_surface, Rgb.PANEL_BG, maze_rect, border_radius=6
        )
        pygame.draw.rect(
            self.maze_surface,
            Rgb.BORDER_BLUE,
            maze_rect,
            width=2,
            border_radius=6,
        )

        collapsed = self.board.collapsed_tiles
        for y in range(self.board.height):
            row = self.board.raw_maze[y]
            py: int = self.offset_y + y * ts
            for x in range(self.board.width):
                px: int = self.offset_x + x * ts
                if (x, y) in collapsed:
                    pygame.draw.rect(
                        self.maze_surface, (42, 14, 24), (px, py, ts, ts)
                    )
                    inset = max(2, ts // 5)
                    inner_rect = (
                        px + inset,
                        py + inset,
                        ts - inset * 2,
                        ts - inset * 2,
                    )
                    pygame.draw.rect(
                        self.maze_surface,
                        (96, 26, 40),
                        inner_rect,
                        width=1,
                    )
                    continue
                val: int = row[x]
                if val == 0:
                    continue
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

        if collapsed:
            safe_rect = pygame.Rect(
                self.offset_x + self.board.zone_min_x * ts,
                self.offset_y + self.board.zone_min_y * ts,
                self.board.safe_width * ts,
                self.board.safe_height * ts,
            )
            pygame.draw.rect(
                self.maze_surface,
                Rgb.DANGER,
                safe_rect,
                width=max(2, th + 1),
            )

        footer_text = (
            "[ARROWS/WASD] Move   •   [SPACE] Dash   •   "
            "[C] Cheats   •   [F11] Fullscreen   •   [ESC] Pause"
        )
        fsurf = self._footer_font.render(footer_text, True, Rgb.MUTED)
        fy = (
            self.screen_h
            - self.footer_height
            + (self.footer_height - fsurf.get_height()) // 2
        )
        self.maze_surface.blit(
            fsurf, ((self.screen_w - fsurf.get_width()) // 2, fy)
        )

    def bake_pacgums(self) -> None:
        """Copy static walls and pre-bake remaining pacgums onto playfield."""
        self.playfield_surface.blit(self.maze_surface, (0, 0))
        if self._pack is None:
            return
        ts: int = self.tile_size
        pacgum_img = self._pack.pacgum_frames[0]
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

    def get_ghost_sprite(self, ghost: GhostController) -> pygame.Surface:
        """Select the appropriate cached animation frame for a ghost."""
        assert self._pack is not None
        if ghost.is_eaten:
            return self._pack.img_eyes
        f_idx: int = (ghost.anim_frame // 2) % 2
        if ghost.data.is_edible:
            flash: bool = (
                ghost.frightened_timer < 120
                and (ghost.frightened_timer // 12) % 2 == 1
            )
            col: str = "white" if flash else "blue"
            return self._pack.ghost_sprites["frightened"][col][f_idx]
        g_dir: str = (
            "up"
            if ghost.current_direction == Direction.NONE
            else ghost.current_direction.lower()
        )
        return self._pack.ghost_sprites[ghost.data.ghost_type][g_dir][f_idx]

    def _get_player_sprite(self, player: PlayerController) -> pygame.Surface:
        """Lookup pre-rotated Pac-Man sprite frame in O(1)."""
        assert self._pack is not None
        angle_idx = (
            round(player.visual_angle / self.ANGLE_STEP) % self.NUM_ANGLES
        )
        chomp_idx = player.anim_frame % 4
        return self._pack.player_rot_frames[angle_idx][chomp_idx]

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

    def _draw_zone_warning(
        self, target_w: int, target_h: int
    ) -> None:
        """Render pulsing warning overlay on collapsing outer ring."""
        if not self.board.can_collapse_zone(target_w, target_h):
            return
        ts = self.tile_size
        shrink_x = self.board.safe_width > target_w and (
            self.board.zone_max_x - self.board.zone_min_x >= 2
        )
        shrink_y = self.board.safe_height > target_h and (
            self.board.zone_max_y - self.board.zone_min_y >= 2
        )
        key = (
            self.screen_w,
            self.screen_h,
            ts,
            self.board.zone_min_x,
            self.board.zone_max_x,
            self.board.zone_min_y,
            self.board.zone_max_y,
            shrink_x,
            shrink_y,
        )
        maze_w = self.board.width * ts
        maze_h = self.board.height * ts
        if self._warn_cache_key != key or self._warn_surf is None:
            self._warn_cache_key = key
            surf = pygame.Surface((maze_w, maze_h), pygame.SRCALPHA)
            min_x = self.board.zone_min_x * ts
            max_x = self.board.zone_max_x * ts
            min_y = self.board.zone_min_y * ts
            max_y = self.board.zone_max_y * ts
            span_w = self.board.safe_width * ts
            span_h = self.board.safe_height * ts
            fill_col = (255, 72, 48, 125)
            edge_col = (255, 185, 64, 220)
            if shrink_x:
                pygame.draw.rect(surf, fill_col, (min_x, min_y, ts, span_h))
                pygame.draw.rect(surf, fill_col, (max_x, min_y, ts, span_h))
            if shrink_y:
                pygame.draw.rect(surf, fill_col, (min_x, min_y, span_w, ts))
                pygame.draw.rect(surf, fill_col, (min_x, max_y, span_w, ts))
            pygame.draw.rect(
                surf, edge_col, (min_x, min_y, span_w, span_h), width=2
            )
            self._warn_surf = surf

        pulse = 0.5 + 0.5 * math.sin(self._pulse_clock * 11.0)
        self._warn_surf.set_alpha(int(120 + 135 * pulse))
        self.screen.blit(self._warn_surf, (self.offset_x, self.offset_y))

    def _draw_ai_paths(self, ghosts: List[GhostController]) -> None:
        """Render color-coded Ghost AI paths and target reticles."""
        ts = self.tile_size
        half = ts // 2
        colors = {
            "blinky": Rgb.RED,
            "pinky": Rgb.PINK,
            "inky": Rgb.CYAN,
            "clyde": Rgb.ORANGE,
        }
        for ghost in ghosts:
            if ghost.respawn_timer > 0:
                continue
            col = colors.get(ghost.data.ghost_type, Rgb.WHITE)
            pts: List[Tuple[int, int]] = [
                (
                    self.offset_x + int(ghost.pixel_x) + half,
                    self.offset_y + int(ghost.pixel_y) + half,
                )
            ]
            for px, py in ghost.planned_path:
                pts.append(
                    (
                        self.offset_x + px * ts + half,
                        self.offset_y + py * ts + half,
                    )
                )
            if len(pts) >= 2:
                pygame.draw.lines(self.screen, col, False, pts, width=2)
                for pt in pts[1::2]:
                    pygame.draw.circle(self.screen, col, pt, 2)

            tx, ty = ghost.current_target
            tcx = self.offset_x + tx * ts + half
            tcy = self.offset_y + ty * ts + half
            r = max(5, ts // 3)
            pygame.draw.rect(
                self.screen,
                col,
                (tcx - r, tcy - r, r * 2, r * 2),
                width=2,
            )
            pygame.draw.line(
                self.screen, col, (tcx - r - 2, tcy), (tcx + r + 2, tcy), 1
            )
            pygame.draw.line(
                self.screen, col, (tcx, tcy - r - 2), (tcx, tcy + r + 2), 1
            )

    def render_all(
        self,
        player: PlayerController,
        ghosts: List[GhostController],
        invincible: bool = False,
        zone_warning: bool = False,
        zone_target_w: int = 16,
        zone_target_h: int = 10,
        shield_active: bool = False,
        ghosts_frozen: bool = False,
        show_ai_paths: bool = False,
        low_spec: bool = False,
        screen_fx: bool = True,
    ) -> None:
        """Blit pre-baked playfield and cached frame-sequence animations."""
        assert self._pack is not None
        self.screen.blit(self.playfield_surface, (0, 0))
        ts: int = self.tile_size
        pack = self._pack
        tick = int(self._pulse_clock * 10.0)

        if zone_warning:
            self._draw_zone_warning(zone_target_w, zone_target_h)

        if self.board.warp_active and self.board.warp_row is not None:
            w_idx = tick % len(pack.warp_left_frames)
            wy = self.offset_y + self.board.warp_row * ts
            self.screen.blit(
                pack.warp_left_frames[w_idx], (self.offset_x, wy)
            )
            self.screen.blit(
                pack.warp_right_frames[w_idx],
                (self.offset_x + (self.board.width - 1) * ts, wy),
            )

        if self.board.super_pacgums:
            s_idx = tick % len(pack.super_frames)
            s_img = pack.super_frames[s_idx]
            for sx, sy in self.board.super_pacgums:
                self.screen.blit(
                    s_img, (self.offset_x + sx * ts, self.offset_y + sy * ts)
                )

        if self.board.powerups:
            for (px_u, py_u), ptype in self.board.powerups.items():
                p_img = pack.powerup_imgs.get(ptype)
                if p_img is not None:
                    self.screen.blit(
                        p_img,
                        (self.offset_x + px_u * ts, self.offset_y + py_u * ts),
                    )

        if self.board.keys:
            k_idx = tick % len(pack.key_frames)
            k_img = pack.key_frames[k_idx]
            for kx, ky in self.board.keys:
                self.screen.blit(
                    k_img, (self.offset_x + kx * ts, self.offset_y + ky * ts)
                )

        if self.board.escape_door is not None:
            ex, ey = self.board.escape_door
            d_idx = tick % len(pack.door_frames)
            self.screen.blit(
                pack.door_frames[d_idx],
                (self.offset_x + ex * ts, self.offset_y + ey * ts),
            )

        if not low_spec:
            for idx, (tx_p, ty_p, _) in enumerate(player.dash_trail):
                t_frame = pack.dash_trail_frames[
                    min(idx, len(pack.dash_trail_frames) - 1)
                ]
                self.screen.blit(
                    t_frame,
                    (self.offset_x + int(tx_p), self.offset_y + int(ty_p)),
                )

        px_screen = self.offset_x + int(player.pixel_x)
        py_screen = self.offset_y + int(player.pixel_y)

        if not low_spec:
            if shield_active:
                self.screen.blit(pack.shield_ring, (px_screen, py_screen))
            if player.dash_active_timer > 0.0:
                self.screen.blit(pack.dash_ring, (px_screen, py_screen))
            elif invincible:
                self.screen.blit(pack.invinc_ring, (px_screen, py_screen))

        self.screen.blit(
            self._get_player_sprite(player), (px_screen, py_screen)
        )

        for ghost in ghosts:
            gx_s = self.offset_x + int(ghost.pixel_x)
            gy_s = self.offset_y + int(ghost.pixel_y)
            self.screen.blit(self.get_ghost_sprite(ghost), (gx_s, gy_s))
            if ghosts_frozen and not ghost.is_eaten:
                self.screen.blit(pack.freeze_ring, (gx_s, gy_s))
            elif ghost.tunnel_slow_timer > 0.0 and not ghost.is_eaten:
                self.screen.blit(pack.slow_ring, (gx_s, gy_s))

        if show_ai_paths:
            self._draw_ai_paths(ghosts)

        for popup in self._popups:
            psurf = self._get_popup_surf(popup.text, popup.color)
            self.screen.blit(
                psurf,
                (int(popup.x - psurf.get_width() // 2), int(popup.y)),
            )

        if (
            screen_fx
            and not low_spec
            and self._flash_timer > 0.0
            and self._flash_color is not None
        ):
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
