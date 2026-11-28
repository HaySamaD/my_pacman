"""Cross-platform path resolution for source and PyInstaller builds."""

from pathlib import Path
import sys
from typing import Optional


def is_frozen() -> bool:
    """Return True when running inside a frozen executable (e.g. PyInstaller).
    """
    return bool(getattr(sys, "frozen", False))


def get_project_root() -> Path:
    """Return repository root directory when running from source."""
    return Path(__file__).resolve().parents[2]


def get_bundle_dir() -> Path:
    """Return base directory containing bundled read-only assets."""
    meipass = getattr(sys, "_MEIPASS", None)
    if is_frozen() and meipass:
        return Path(meipass).resolve()
    return get_project_root()


def get_app_dir() -> Path:
    """Return directory containing the executable or main script."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return get_project_root()


def resolve_asset_path(*parts: str) -> str:
    """Resolve an asset file path across CWD, app dir, and bundle dir."""
    rel = Path("assets").joinpath(*parts)
    candidates = [
        get_bundle_dir() / rel,
        get_app_dir() / rel,
        Path.cwd() / rel,
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return str(candidates[0])


def resolve_config_path(cli_arg: Optional[str]) -> Optional[Path]:
    """Resolve configuration file path from CLI arg or default locations.

    When ``cli_arg`` is ``None`` (such as double-clicking the executable or
    running without arguments), searches beside the executable/script, CWD,
    and bundled data. Returns ``None`` if no default config file exists.
    """
    if cli_arg is not None:
        raw = Path(cli_arg)
        if raw.is_absolute() or raw.exists():
            return raw
        for base in (get_app_dir(), get_bundle_dir()):
            candidate = base / raw
            if candidate.exists():
                return candidate
        return raw

    for base in (get_app_dir(), Path.cwd(), get_bundle_dir()):
        candidate = base / "config.json"
        if candidate.is_file():
            return candidate
    return None


def resolve_highscore_path(
    filename: str, config_path: Optional[Path] = None
) -> str:
    """Resolve persistent highscore JSON path in a writable location."""
    target = Path(filename)
    if target.is_absolute():
        return str(target)

    bundle_dir = get_bundle_dir()
    if config_path is not None:
        cfg_dir = config_path.resolve().parent
        if cfg_dir != bundle_dir or not is_frozen():
            return str(cfg_dir / target)

    return str(get_app_dir() / target)


def resolve_settings_path(filename: str = "settings.json") -> str:
    """Resolve persistent user settings JSON path beside app/script."""
    target = Path(filename)
    if target.is_absolute():
        return str(target)
    return str(get_app_dir() / target)
