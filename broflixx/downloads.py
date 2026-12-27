"""Resumable downloads for authorized provider sources only."""

from __future__ import annotations

from pathlib import Path

import requests

from broflixx.extension import PlaybackSource
from broflixx.sources import LEGAL_SOURCE_KINDS, validate_source_url


def download_source(source: PlaybackSource, destination: Path, *, session: requests.Session | None = None,
                    timeout: float = 30.0, chunk_size: int = 1024 * 1024) -> Path:
    if not source.authorized or not source.playable or source.kind not in LEGAL_SOURCE_KINDS:
        raise ValueError("only authorized, playable legal sources may be downloaded")
    if not validate_source_url(source.url) or not source.url.startswith(("http://", "https://")):
        raise ValueError("downloads require an HTTP(S) source URL")
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    current = partial.stat().st_size if partial.exists() else 0
    client = session or requests.Session()
    headers = {"Range": f"bytes={current}-"} if current else {}
    response = client.get(source.url, headers=headers, stream=True, timeout=timeout)
    response.raise_for_status()
    append = current > 0 and response.status_code == 206
    if not append:
        current = 0
    mode = "ab" if append else "wb"
    with partial.open(mode) as handle:
        for chunk in response.iter_content(chunk_size=chunk_size):
            if chunk:
                handle.write(chunk)
    partial.replace(destination)
    return destination
