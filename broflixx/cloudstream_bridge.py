"""Opt-in JSON-lines bridge to a separately built, trusted CloudStream JVM adapter.

The bridge is intentionally disabled unless BROFLIXX_CLOUDSTREAM_BRIDGE is a
JSON array command and the provider is explicitly enabled. No shell is used.
"""

import json
import os
import subprocess
import threading
from collections.abc import Sequence

from broflixx.extension import PlaybackSource, ProviderExtension, ProviderMovie
from broflixx.sources import LEGAL_SOURCE_KINDS, validate_source_url


class CloudStreamBridgeError(RuntimeError):
    pass


class CloudStreamBridgeExtension(ProviderExtension):
    name = "CloudStream JVM bridge"
    version = "0.1.0"
    content_types = ("movie", "approved_cloudstream_adapter")
    enabled_by_default = False

    def __init__(self, command: Sequence[str] | None = None, timeout: float = 15.0):
        configured = command or _command_from_environment()
        self.command = list(configured) if configured else []
        self.timeout = timeout
        self._process: subprocess.Popen[str] | None = None
        self._lock = threading.Lock()

    @property
    def configured(self) -> bool:
        return bool(self.command)

    def _request(self, payload: dict[str, object]) -> dict:
        if not self.command:
            raise CloudStreamBridgeError("BROFLIXX_CLOUDSTREAM_BRIDGE is not configured")
        with self._lock:
            process = self._ensure_process()
            try:
                assert process.stdin is not None and process.stdout is not None
                process.stdin.write(json.dumps(payload, separators=(",", ":")) + "\n")
                process.stdin.flush()
                line = _readline_with_timeout(process.stdout, self.timeout)
                response = json.loads(line)
            except (BrokenPipeError, OSError, json.JSONDecodeError, TimeoutError) as exc:
                self._stop_process()
                raise CloudStreamBridgeError(f"bridge request failed: {exc}") from exc
            if not isinstance(response, dict):
                raise CloudStreamBridgeError("bridge response must be a JSON object")
            if response.get("ok") is False:
                raise CloudStreamBridgeError(str(response.get("error") or "bridge returned an error"))
            return response

    def _ensure_process(self) -> subprocess.Popen[str]:
        if self._process is None or self._process.poll() is not None:
            self._process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, shell=False, bufsize=1)
        return self._process

    def _stop_process(self) -> None:
        if self._process is not None and self._process.poll() is None:
            self._process.kill()
            self._process.wait(timeout=2)
        self._process = None

    def search(self, query: str) -> Sequence[ProviderMovie]:
        response = self._request({"op": "search", "query": query})
        return [_movie_from_json(item) for item in response.get("results", []) if isinstance(item, dict)]

    def details(self, movie: ProviderMovie) -> ProviderMovie:
        response = self._request({"op": "details", "id": movie.id})
        item = response.get("movie")
        return _movie_from_json(item) if isinstance(item, dict) else movie

    def sources(self, movie: ProviderMovie) -> Sequence[PlaybackSource]:
        response = self._request({"op": "sources", "id": movie.id})
        sources = []
        for item in response.get("sources", []):
            if not isinstance(item, dict):
                continue
            source = _source_from_json(item, movie)
            if source is not None:
                sources.append(source)
        return sources

    def healthcheck(self) -> tuple[bool, str]:
        if not self.configured:
            return False, "bridge command is not configured"
        try:
            response = self._request({"op": "health"})
            return bool(response.get("ready", response.get("ok", False))), str(response.get("message", "bridge reachable"))
        except CloudStreamBridgeError as exc:
            return False, str(exc)

    def close(self) -> None:
        with self._lock:
            self._stop_process()


def _command_from_environment() -> list[str]:
    raw = os.getenv("BROFLIXX_CLOUDSTREAM_BRIDGE", "")
    if not raw:
        return []
    try:
        command = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CloudStreamBridgeError("BROFLIXX_CLOUDSTREAM_BRIDGE must be a JSON array") from exc
    if not isinstance(command, list) or not command or not all(isinstance(part, str) and part for part in command):
        raise CloudStreamBridgeError("BROFLIXX_CLOUDSTREAM_BRIDGE must be a non-empty string array")
    return command


def _readline_with_timeout(stream, timeout: float) -> str:
    result: list[str] = []
    error: list[BaseException] = []

    def read() -> None:
        try:
            result.append(stream.readline())
        except BaseException as exc:  # propagate to caller
            error.append(exc)

    thread = threading.Thread(target=read, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError("bridge response timed out")
    if error:
        raise error[0]
    if not result or not result[0]:
        raise CloudStreamBridgeError("bridge closed stdout")
    return result[0]


def _movie_from_json(item: dict) -> ProviderMovie:
    provider = str(item.get("provider") or "CloudStream approved adapter")
    return ProviderMovie(str(item.get("id") or ""), str(item.get("title") or "Untitled"), provider, year=_int_or_none(item.get("year")), overview=str(item.get("overview") or ""), language=str(item.get("language") or ""), external_ids={str(k): str(v) for k, v in (item.get("external_ids") or {}).items()}, metadata={"cloudstream": True, **(item.get("metadata") if isinstance(item.get("metadata"), dict) else {})})


def _source_from_json(item: dict, movie: ProviderMovie) -> PlaybackSource | None:
    url = str(item.get("url") or "")
    kind = str(item.get("kind") or "")
    authorized = bool(item.get("authorized", False))
    playable = bool(item.get("playable", False))
    # The bridge is never allowed to upgrade an unverified source into a playable one.
    if not validate_source_url(url) or kind not in LEGAL_SOURCE_KINDS or not authorized:
        return None
    return PlaybackSource(str(item.get("source_id") or f"cloudstream:{movie.id}"), movie.provider, movie.title, url, kind=kind, quality=str(item.get("quality") or "unknown"), language=str(item.get("language") or movie.language), subtitles=[str(value) for value in item.get("subtitles", []) if isinstance(value, str) and validate_source_url(value)], authorized=True, playable=playable, metadata={"cloudstream": True})


def _int_or_none(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
