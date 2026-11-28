"""Difficulty profiles, win modes, side missions, and level progression."""

from dataclasses import dataclass
import random
from typing import Dict, List, Optional, Tuple

from ..d1_helpers import Rgb
from .m2_pydantic_classes import Config


class WinMode:
    """Per-level win condition identifiers."""

    COLLECT_PACGUMS: str = "COLLECT_PACGUMS"
    KEYS_ESCAPE: str = "KEYS_ESCAPE"
    SURVIVE: str = "SURVIVE"


class MissionType:
    """Per-level optional side mission identifiers."""

    SPEEDRUN: str = "SPEEDRUN"
    GHOST_HUNTER: str = "GHOST_HUNTER"
    UNTOUCHABLE: str = "UNTOUCHABLE"


@dataclass(frozen=True)
class DifficultyProfile:
    """Immutable gameplay modifiers for a selectable difficulty tier."""

    key: str
    name: str
    subtitle: str
    tagline: str
    accent_color: Tuple[int, int, int]
    lives_override: Optional[int]
    lives_offset: int
    player_speed_mult: float
    ghost_speed_mult: float
    frightened_seconds: float
    super_pacgum_count: int
    super_pacgum_spawn_interval: float
    super_pacgum_min_dist_ratio: float
    super_pacgum_max_dist_ratio: float
    super_pacgum_relocate_on_zone: bool
    pacgum_density_mult: float
    timer_mult: float
    zone_interval: float
    storm_lethal: bool
    elroy_speed_boost: float
    dash_cooldown: float
    ai_aggression: float
    survival_duration: float
    powerup_spawn_interval: float

    @property
    def super_pacgums_enabled(self) -> bool:
        """Return True if dynamic Super-Pacgum spawning is enabled."""
        return (
            self.super_pacgum_count > 0
            and self.super_pacgum_spawn_interval > 0.0
        )

    def effective_lives(self, base_lives: int) -> int:
        """Return starting lives scaled from config or fixed override."""
        if self.lives_override is not None:
            return max(1, self.lives_override)
        return max(1, base_lives + self.lives_offset)

    def effective_level_time(self, base_time: int) -> int:
        """Return level countdown seconds scaled from config base timer."""
        return max(30, round(base_time * self.timer_mult))

    def frightened_frames(self, fps: int = 60) -> int:
        """Return frightened state duration in simulation frames."""
        return max(0, round(self.frightened_seconds * fps))


DIFFICULTY_PROFILES: Tuple[DifficultyProfile, ...] = (
    DifficultyProfile(
        key="goo_goo_ga_ga",
        name="Goo Goo Ga Ga",
        subtitle="Super Easy",
        tagline="Cozy corridors, extra lives, and frequent nearby pellets.",
        accent_color=Rgb.SUCCESS,
        lives_override=None,
        lives_offset=2,
        player_speed_mult=1.15,
        ghost_speed_mult=0.65,
        frightened_seconds=10.0,
        super_pacgum_count=4,
        super_pacgum_spawn_interval=10.0,
        super_pacgum_min_dist_ratio=0.20,
        super_pacgum_max_dist_ratio=0.45,
        super_pacgum_relocate_on_zone=True,
        pacgum_density_mult=0.75,
        timer_mult=1.3334,
        zone_interval=18.0,
        storm_lethal=False,
        elroy_speed_boost=1.08,
        dash_cooldown=4.0,
        ai_aggression=0.35,
        survival_duration=35.0,
        powerup_spawn_interval=14.0,
    ),
    DifficultyProfile(
        key="training_wheels",
        name="Training Wheels",
        subtitle="Easy",
        tagline="Smart ghosts at a relaxed pace to learn routes and angles.",
        accent_color=Rgb.CYAN,
        lives_override=None,
        lives_offset=1,
        player_speed_mult=1.05,
        ghost_speed_mult=0.80,
        frightened_seconds=8.5,
        super_pacgum_count=4,
        super_pacgum_spawn_interval=12.0,
        super_pacgum_min_dist_ratio=0.35,
        super_pacgum_max_dist_ratio=0.65,
        super_pacgum_relocate_on_zone=True,
        pacgum_density_mult=0.90,
        timer_mult=1.1667,
        zone_interval=15.0,
        storm_lethal=False,
        elroy_speed_boost=1.10,
        dash_cooldown=4.5,
        ai_aggression=0.55,
        survival_duration=38.0,
        powerup_spawn_interval=17.0,
    ),
    DifficultyProfile(
        key="respectable",
        name="Respectable",
        subtitle="Normal",
        tagline="Balanced arcade pacing with coordinated ghost ambushes.",
        accent_color=Rgb.YELLOW,
        lives_override=None,
        lives_offset=0,
        player_speed_mult=1.00,
        ghost_speed_mult=0.95,
        frightened_seconds=7.0,
        super_pacgum_count=4,
        super_pacgum_spawn_interval=15.0,
        super_pacgum_min_dist_ratio=0.55,
        super_pacgum_max_dist_ratio=0.85,
        super_pacgum_relocate_on_zone=True,
        pacgum_density_mult=1.00,
        timer_mult=1.00,
        zone_interval=12.0,
        storm_lethal=False,
        elroy_speed_boost=1.14,
        dash_cooldown=5.0,
        ai_aggression=0.75,
        survival_duration=42.0,
        powerup_spawn_interval=20.0,
    ),
    DifficultyProfile(
        key="sweaty",
        name="Sweaty",
        subtitle="Hard",
        tagline="Distant power pellets, fast hunters, lethal storm edge.",
        accent_color=Rgb.ORANGE,
        lives_override=None,
        lives_offset=0,
        player_speed_mult=1.00,
        ghost_speed_mult=1.05,
        frightened_seconds=5.0,
        super_pacgum_count=4,
        super_pacgum_spawn_interval=18.0,
        super_pacgum_min_dist_ratio=0.75,
        super_pacgum_max_dist_ratio=1.00,
        super_pacgum_relocate_on_zone=False,
        pacgum_density_mult=1.15,
        timer_mult=0.8889,
        zone_interval=9.5,
        storm_lethal=True,
        elroy_speed_boost=1.18,
        dash_cooldown=5.5,
        ai_aggression=0.90,
        survival_duration=45.0,
        powerup_spawn_interval=26.0,
    ),
    DifficultyProfile(
        key="nightmare",
        name="Nightmare",
        subtitle="Very Hard",
        tagline="Zero Super-Pacgums. Pure pathing, juking, and nerves.",
        accent_color=Rgb.DANGER,
        lives_override=None,
        lives_offset=-1,
        player_speed_mult=1.05,
        ghost_speed_mult=1.15,
        frightened_seconds=0.0,
        super_pacgum_count=0,
        super_pacgum_spawn_interval=0.0,
        super_pacgum_min_dist_ratio=0.0,
        super_pacgum_max_dist_ratio=0.0,
        super_pacgum_relocate_on_zone=False,
        pacgum_density_mult=1.30,
        timer_mult=0.8334,
        zone_interval=7.5,
        storm_lethal=True,
        elroy_speed_boost=1.22,
        dash_cooldown=6.0,
        ai_aggression=1.15,
        survival_duration=48.0,
        powerup_spawn_interval=32.0,
    ),
    DifficultyProfile(
        key="ultra_nightmare",
        name="Ultra-Nightmare",
        subtitle="Impossible",
        tagline="One life, no mercy, relentless speed, rapid zone collapse.",
        accent_color=Rgb.PINK,
        lives_override=1,
        lives_offset=0,
        player_speed_mult=1.10,
        ghost_speed_mult=1.28,
        frightened_seconds=0.0,
        super_pacgum_count=0,
        super_pacgum_spawn_interval=0.0,
        super_pacgum_min_dist_ratio=0.0,
        super_pacgum_max_dist_ratio=0.0,
        super_pacgum_relocate_on_zone=False,
        pacgum_density_mult=1.45,
        timer_mult=0.7223,
        zone_interval=6.0,
        storm_lethal=True,
        elroy_speed_boost=1.25,
        dash_cooldown=6.5,
        ai_aggression=1.35,
        survival_duration=50.0,
        powerup_spawn_interval=40.0,
    ),
)

_PROFILE_LOOKUP: Dict[str, DifficultyProfile] = {
    p.key: p for p in DIFFICULTY_PROFILES
}
for _prof in DIFFICULTY_PROFILES:
    _PROFILE_LOOKUP[_prof.name.lower()] = _prof


def get_difficulty_profile(identifier: str) -> DifficultyProfile:
    """Resolve a DifficultyProfile by key or display name."""
    norm = identifier.strip().lower()
    return _PROFILE_LOOKUP.get(norm, DIFFICULTY_PROFILES[2])


@dataclass(frozen=True)
class LevelSpec:
    """Generated dimensions, item counts, and finale flags for a level."""

    level_num: int
    width: int
    height: int
    target_pacgums: int
    super_pacgums: int
    is_zone_collapse: bool
    zone_target_width: int = 16
    zone_target_height: int = 10


def pick_random_win_mode(
    level_num: int,
    rng: Optional[random.Random] = None,
) -> str:
    """Pick randomized win mode for Levels 1-9 / Endless; L10 is Collect."""
    if level_num == 10:
        return WinMode.COLLECT_PACGUMS
    picker = rng if rng is not None else random
    return picker.choice(
        (WinMode.COLLECT_PACGUMS, WinMode.KEYS_ESCAPE, WinMode.SURVIVE)
    )


def pick_side_mission(
    difficulty: DifficultyProfile,
    win_mode: str,
    rng: Optional[random.Random] = None,
) -> str:
    """Select an achievable side mission for the current level and tier."""
    pool: List[str] = [MissionType.UNTOUCHABLE]
    if win_mode != WinMode.SURVIVE:
        pool.append(MissionType.SPEEDRUN)
    if difficulty.super_pacgums_enabled:
        pool.append(MissionType.GHOST_HUNTER)
    picker = rng if rng is not None else random
    return picker.choice(pool)


def generate_endless_level_spec(
    level_num: int,
    config: Config,
    difficulty: DifficultyProfile,
) -> LevelSpec:
    """Generate scaling LevelSpec for Endless Mode (Level 11+)."""
    avg_cfg_pg = sum(lvl.pacgum for lvl in config.levels_data) / max(
        1, len(config.levels_data)
    )
    base_ref = max(20.0, min(46.0, avg_cfg_pg))
    cycle = (level_num - 11) % 4
    widths = (38, 30, 24, 46)
    heights = (18, 16, 13, 22)
    w = widths[cycle]
    h = heights[cycle]
    is_zone = cycle == 3
    scale = 1.0 + 0.08 * min(10, level_num - 10)
    raw_pg = base_ref * (3.2 if is_zone else 1.8) * scale
    scaled = round(raw_pg * difficulty.pacgum_density_mult)
    cap = max(24, int(w * h * 0.78) - 10)
    return LevelSpec(
        level_num=level_num,
        width=w,
        height=h,
        target_pacgums=min(scaled, cap),
        super_pacgums=0,
        is_zone_collapse=is_zone,
        zone_target_width=16,
        zone_target_height=10,
    )


def generate_level_progression(
    config: Config,
    difficulty: DifficultyProfile,
) -> List[LevelSpec]:
    """Generate dynamic 10-level progression scaled from config & tier."""
    total_levels = max(1, len(config.levels_data))
    avg_cfg_pg = sum(lvl.pacgum for lvl in config.levels_data) / total_levels
    base_ref = max(20.0, min(46.0, avg_cfg_pg))

    specs: List[LevelSpec] = []
    prev_pg: int = 0
    shrink_levels = max(1, total_levels - 1)

    for lvl in range(1, total_levels + 1):
        if lvl < total_levels:
            denom = max(1, shrink_levels - 1)
            t = (lvl - 1) / denom
            width = round(46 - t * (46 - 16))
            height = round(22 - t * (22 - 10))
            raw_pg = base_ref * (0.60 + 0.19 * (lvl - 1))
            scaled = max(12, round(raw_pg * difficulty.pacgum_density_mult))
            max_cap = max(12, int(width * height * 0.85) - 6)
            target_pg = min(scaled, max_cap)
            if prev_pg > 0 and target_pg <= prev_pg:
                target_pg = min(max_cap, prev_pg + 1)
            prev_pg = target_pg
            specs.append(
                LevelSpec(
                    level_num=lvl,
                    width=width,
                    height=height,
                    target_pacgums=target_pg,
                    super_pacgums=0,
                    is_zone_collapse=False,
                )
            )
        else:
            width = 46
            height = 22
            raw_pg = base_ref * 4.5
            scaled = round(raw_pg * difficulty.pacgum_density_mult)
            target_pg = max(prev_pg + 20, scaled)
            target_pg = min(target_pg, (width * height) - 40)
            specs.append(
                LevelSpec(
                    level_num=lvl,
                    width=width,
                    height=height,
                    target_pacgums=target_pg,
                    super_pacgums=0,
                    is_zone_collapse=True,
                    zone_target_width=16,
                    zone_target_height=10,
                )
            )
    return specs
