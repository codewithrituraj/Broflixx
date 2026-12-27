"""Parser for user-provided M3U playlists.

Broflixx does not bundle or discover third-party channel lists. Users must
provide a playlist they are authorized to access.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


@dataclass(frozen=True)
class Channel:
    name: str
    url: str
    group: str = "Other"


def parse_m3u(path: Path) -> list[Channel]:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    channels: list[Channel] = []
    pending_name = ""
    pending_group = "Other"
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            pending_name = line.rsplit(",", 1)[-1].strip() or "Untitled channel"
            pending_group = _attribute(line, "group-title") or "Other"
            continue
        if line.startswith("#"):
            continue
        parsed = urlparse(line)
        if parsed.scheme not in {"http", "https", "file"}:
            continue
        channels.append(Channel(pending_name or parsed.path.rsplit("/", 1)[-1] or "Untitled channel", line, pending_group))
        pending_name, pending_group = "", "Other"
    return channels


def _attribute(line: str, name: str) -> str:
    marker = f'{name}="'
    start = line.find(marker)
    if start < 0:
        return ""
    start += len(marker)
    end = line.find('"', start)
    return line[start:] if end < 0 else line[start:end]
