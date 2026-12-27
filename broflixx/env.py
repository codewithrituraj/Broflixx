"""Load local, ignored environment configuration without exposing secrets."""

from __future__ import annotations

import os
from pathlib import Path

from broflixx.storage import config_dir


def load_environment() -> None:
    """Load simple KEY=value files; existing shell variables always win."""
    candidates = [Path.cwd() / ".env", config_dir() / ".env"]
    for path in candidates:
        _load_file(path)


def _load_file(path: Path) -> None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key and key.isidentifier():
            os.environ.setdefault(key, value)
