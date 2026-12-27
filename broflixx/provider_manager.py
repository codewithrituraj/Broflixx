"""Provider discovery, lifecycle, error isolation, and source caching."""

import hashlib
import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from importlib import metadata
from pathlib import Path
from typing import Any

from broflixx.extension import PlaybackSource, ProviderExtension, ProviderMovie
from broflixx.cloudstream_bridge import CloudStreamBridgeExtension
from broflixx.providers.archive import InternetArchiveExtension, InternetArchiveProvider
from broflixx.providers.dailymotion import DailymotionExtension
from broflixx.providers.local import LocalFilesExtension
from broflixx.providers.youtube import YouTubeExtension
from broflixx.sources import validate_source_url
from broflixx.storage import config_dir

log = logging.getLogger(__name__)


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")


class LegacyExtension(ProviderExtension):
    """Adapter preserving the original Provider interface."""

    def __init__(self, provider):
        self.provider = provider
        self.name = provider.name
        self.version = "legacy"

    def search(self, query: str):
        results = []
        for video in self.provider.search(query):
            results.append(ProviderMovie(video.id, video.title, self.name, year=video.year, overview=video.description, metadata={"video": video}))
        return results

    def sources(self, movie: ProviderMovie):
        video = movie.metadata.get("video")
        if video is None:
            return []
        url = self.provider.get_stream(video)
        if not url or not validate_source_url(url):
            return []
        return [PlaybackSource(f"{slug(self.name)}:{movie.id}", self.name, movie.title, url, kind=_kind(self.name), authorized=self.name == "Internet Archive", playable=True)]


def _kind(provider: str) -> str:
    if provider == "Internet Archive":
        return "public_domain"
    if provider in {"YouTube", "Dailymotion"}:
        return "authorized_third_party"
    return "unverified"


class ProviderManager:
    """Manage trusted built-ins and explicitly enabled installed extensions."""

    def __init__(self, settings_path: Path | None = None):
        self.settings_path = settings_path or config_dir() / "providers.json"
        self.cache_path = self.settings_path.with_name("sources.json")
        self.settings = self._read_settings()
        self.extensions: dict[str, ProviderExtension] = {}
        self.errors: dict[str, str] = {}
        self._cache: dict[str, dict[str, Any]] = self._read_json(self.cache_path)
        self._register_builtins()
        self._discover_installed()

    def _register_builtins(self) -> None:
        for extension in [LocalFilesExtension(), InternetArchiveExtension(), YouTubeExtension(), DailymotionExtension(), CloudStreamBridgeExtension()]:
            self.extensions[slug(extension.name)] = extension

    def _discover_installed(self) -> None:
        try:
            entries = metadata.entry_points(group="broflixx.providers")
        except TypeError:  # Python 3.10 compatibility
            entries = metadata.entry_points().get("broflixx.providers", [])
        for entry in entries:
            key = slug(entry.name)
            if key in self.extensions:
                continue
            # Discover metadata without importing extension code. Loading is explicit.
            self.extensions[key] = _EntryPointExtension(entry)

    def statuses(self) -> list[dict[str, object]]:
        rows = []
        for key, extension in sorted(self.extensions.items()):
            rows.append({"id": key, "name": extension.name, "version": extension.version, "enabled": self.is_enabled(key), "status": self.errors.get(key, "ready"), "content_types": ", ".join(extension.content_types)})
        return rows

    def is_enabled(self, provider_id: str) -> bool:
        extension = self.extensions.get(provider_id)
        default = bool(getattr(extension, "enabled_by_default", True)) and not isinstance(extension, _EntryPointExtension)
        return self.settings.get(provider_id, default) is not False

    def set_enabled(self, provider_id: str, enabled: bool) -> bool:
        if provider_id not in self.extensions:
            return False
        self.settings[provider_id] = enabled
        self._write_json(self.settings_path, self.settings)
        return True

    def search(self, query: str) -> list[ProviderMovie]:
        results: list[ProviderMovie] = []
        seen: dict[tuple[str, int | None], ProviderMovie] = {}
        enabled = [(key, extension) for key, extension in self.extensions.items() if self.is_enabled(key)]
        with ThreadPoolExecutor(max_workers=max(1, min(8, len(enabled)))) as pool:
            futures = {pool.submit(extension.search, query): (key, extension) for key, extension in enabled}
            for future in as_completed(futures):
                key, extension = futures[future]
                try:
                    provider_results = future.result()
                    for movie in provider_results:
                        identity = (_normal_title(movie.title), movie.year)
                        if identity not in seen:
                            results.append(movie)
                            seen[identity] = movie
                        else:
                            primary = seen[identity]
                            variants = primary.metadata.setdefault("_provider_variants", [primary])
                            if isinstance(variants, list):
                                variants.append(movie)
                except Exception as exc:
                    self.errors[key] = str(exc)
                    log.warning("Provider %s failed: %s", extension.name, exc)
        return results

    def test(self) -> list[dict[str, object]]:
        """Run each enabled provider's health check and measure response time."""
        rows = []
        for key, extension in self.extensions.items():
            if not self.is_enabled(key):
                continue
            started = time.perf_counter()
            try:
                ok, message = extension.healthcheck()
            except Exception as exc:
                ok, message = False, str(exc)
            rows.append({"id": key, "name": extension.name, "ok": ok, "message": message, "milliseconds": round((time.perf_counter() - started) * 1000, 1)})
            if not ok:
                self.errors[key] = str(message)
        return rows

    def sources(self, query: str) -> list[PlaybackSource]:
        found: list[PlaybackSource] = []
        for movie in self.search(query):
            variants = movie.metadata.get("_provider_variants", [movie])
            for variant in variants if isinstance(variants, list) else [movie]:
                key = slug(variant.provider)
                extension = self.extensions.get(key)
                if not extension:
                    continue
                try:
                    for source in extension.sources(variant):
                        if validate_source_url(source.url):
                            found.append(source)
                except Exception as exc:
                    self.errors[key] = str(exc)
        self._cache = {source.source_id: _source_record(source) for source in found}
        self._write_json(self.cache_path, self._cache)
        return found

    def get_cached_source(self, source_id: str) -> PlaybackSource | None:
        data = self._cache.get(source_id)
        if not data:
            return None
        source = PlaybackSource(**data)
        return source if validate_source_url(source.url) else None

    def _read_settings(self) -> dict[str, Any]:
        return self._read_json(self.settings_path)

    @staticmethod
    def _read_json(path: Path) -> dict[str, Any]:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            return value if isinstance(value, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    @staticmethod
    def _write_json(path: Path, value: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2), encoding="utf-8")


class _EntryPointExtension(ProviderExtension):
    """Metadata-only placeholder until the user explicitly enables it."""

    def __init__(self, entry):
        self.entry = entry
        self.name = entry.name
        self.version = "external"
        self.content_types = ("unknown",)

    def _load(self) -> ProviderExtension:
        loaded = self.entry.load()
        instance = loaded() if isinstance(loaded, type) else loaded
        if not isinstance(instance, ProviderExtension):
            raise TypeError("entry point must provide ProviderExtension")
        return instance

    def search(self, query: str):
        return self._load().search(query)

    def sources(self, movie: ProviderMovie):
        return self._load().sources(movie)


def _normal_title(title: str) -> str:
    return hashlib.sha1(re.sub(r"[^a-z0-9]", "", title.casefold()).encode()).hexdigest()


def _source_record(source: PlaybackSource) -> dict[str, Any]:
    """Persist only the stable, JSON-safe source contract."""
    return {
        "source_id": source.source_id,
        "provider": source.provider,
        "title": source.title,
        "url": source.url,
        "kind": source.kind,
        "quality": source.quality,
        "language": source.language,
        "subtitles": list(source.subtitles),
        "authorized": source.authorized,
        "playable": source.playable,
        "metadata": {},
    }
