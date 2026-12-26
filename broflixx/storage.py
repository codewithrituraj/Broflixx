import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

from broflixx.models import Video


def config_dir() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming"))
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    path = root / "broflixx"
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write-test"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return path
    except OSError:
        # Useful in locked-down containers and test sandboxes.
        fallback = Path.cwd() / ".broflixx"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


class Library:
    def __init__(self, directory: Path | None = None):
        self.directory = directory or config_dir()
        self.watchlist_path = self.directory / "watchlist.json"
        self.history_path = self.directory / "history.json"

    def _read(self, path: Path) -> list[dict[str, Any]]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _write(self, path: Path, data: list[dict[str, Any]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def add_watchlist(self, video: Video) -> None:
        items = self._read(self.watchlist_path)
        if not any(x.get("provider") == video.provider and x.get("id") == video.id for x in items):
            items.append(asdict(video))
            self._write(self.watchlist_path, items)

    def watchlist(self) -> list[dict[str, Any]]:
        return self._read(self.watchlist_path)

    def record(self, video: Video) -> None:
        items = self._read(self.history_path)
        items.append(asdict(video))
        self._write(self.history_path, items)

    def history(self) -> list[dict[str, Any]]:
        return self._read(self.history_path)
