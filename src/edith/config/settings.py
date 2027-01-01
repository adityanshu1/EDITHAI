"""User settings, read from %LOCALAPPDATA%\\EDITH\\settings.toml."""
import json
import logging
import os
import tomllib
from dataclasses import asdict, dataclass, fields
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
    speak: str = "on"
    wake: str = "off"
    folders: str = ""  # extra allowed folders, separated by ;
    microphone: str = ""  # empty means the Windows default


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


def save_settings(settings: Settings, path: Path | None = None) -> None:
    path = path or data_dir() / "settings.toml"
    lines = [f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in asdict(settings).items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
