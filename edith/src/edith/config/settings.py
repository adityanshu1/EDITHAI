"""User settings, read from %LOCALAPPDATA%\\EDITH\\settings.toml."""
import logging
import os
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path


def data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    path = Path(base) / "EDITH"
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass(frozen=True)
class Settings:
    user_name: str = "You"
    model: str = "qwen3.5:9b"
    web_access: str = "on"


def load_settings(path: Path | None = None) -> Settings:
    """Return saved settings; fall back to defaults if missing or invalid."""
    path = path or data_dir() / "settings.toml"
    if not path.exists():
        return Settings()
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        logging.getLogger(__name__).exception("Could not read %s", path)
        return Settings()
    names = {f.name for f in fields(Settings)}
    return Settings(**{k: v for k, v in raw.items() if k in names and isinstance(v, str)})
