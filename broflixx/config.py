"""Local Broflixx preferences."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from broflixx.storage import config_dir


@dataclass
class Settings:
    player: str = "auto"
    resolution: str = "Auto"
    subtitle_language: str = ""
    theme: str = "textual-dark"
    download_dir: str = ""
    library_folders: list[str] = field(default_factory=list)


def settings_path() -> Path:
    return config_dir() / "settings.json"


def load_settings(path: Path | None = None) -> Settings:
    target = path or settings_path()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            allowed = {key: value for key, value in data.items() if key in Settings.__dataclass_fields__}
            return Settings(**allowed)
    except (OSError, json.JSONDecodeError, TypeError):
        pass
    return Settings()


def save_settings(settings: Settings, path: Path | None = None) -> Path:
    target = path or settings_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")
    return target
