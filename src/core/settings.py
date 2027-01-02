"""Load the game's settings from data/config.json.

Usage:
    from src.core.settings import get_settings

    settings = get_settings()
    print(settings.world.day_length_seconds)
"""
import json
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

# settings.py lives in src/core/, so the project root is two folders up.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "data" / "config.json"

REQUIRED_SECTIONS = (
    "world",
    "player",
    "survival",
    "combat",
    "crafting",
    "food",
    "spawning",
)


class SettingsError(Exception):
    """Raised when the settings file is missing or broken."""


def _to_namespace(value):
    """Turn nested dicts into objects so settings.world.half_size works."""
    if isinstance(value, dict):
        return SimpleNamespace(**{k: _to_namespace(v) for k, v in value.items()})
    return value


def load_settings(path=CONFIG_PATH):
    """Read the JSON file at `path` and return the settings object."""
    path = Path(path)
    try:
        with open(path, encoding="utf-8-sig") as file:
            data = json.load(file)
    except FileNotFoundError:
        raise SettingsError(f"Settings file not found: {path}") from None
    except json.JSONDecodeError as error:
        raise SettingsError(
            f"Settings file is not valid JSON ({path}): {error}"
        ) from None

    missing = [name for name in REQUIRED_SECTIONS if name not in data]
    if missing:
        raise SettingsError(f"Settings file is missing sections: {', '.join(missing)}")
    return _to_namespace(data)


@lru_cache(maxsize=1)
def get_settings():
    """Return the shared settings, loading the file only the first time."""
    return load_settings()