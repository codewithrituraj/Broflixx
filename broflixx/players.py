"""Safe detection and selection of local media players."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Player:
    name: str
    executable: str
    available: bool
    platform: str = ""


def detect_players() -> list[Player]:
    candidates = [("mpv", "mpv"), ("VLC", "vlc"), ("IINA", "iina")]
    players: list[Player] = []
    for name, command in candidates:
        executable = shutil.which(command)
        if not executable and name == "IINA":
            mac_path = Path("/Applications/IINA.app/Contents/MacOS/iina")
            executable = str(mac_path) if mac_path.is_file() else None
        players.append(Player(name, executable or command, bool(executable)))
    return players


def choose_player(preferred: str = "auto") -> Player | None:
    players = detect_players()
    if preferred.casefold() != "auto":
        wanted = preferred.casefold()
        return next((player for player in players if player.name.casefold() == wanted and player.available), None)
    return next((player for player in players if player.available), None)
