from collections.abc import Sequence
from pathlib import Path
from urllib.parse import quote

import requests

from broflixx.extension import PlaybackSource, ProviderExtension, ProviderMovie
from broflixx.models import Video
from broflixx.providers.base import Provider


class InternetArchiveProvider(Provider):
    name = "Internet Archive"
    search_url = "https://archive.org/advancedsearch.php"
    metadata_url = "https://archive.org/metadata/{identifier}"

    def __init__(self, session: requests.Session | None = None, timeout: float = 10.0):
        self.session = session or requests.Session()
        self.timeout = timeout

    def search(self, query: str) -> Sequence[Video]:
        params = {"q": f'collection:feature_films AND title:({query})', "fl[]": ["identifier", "title", "year"], "rows": 25, "output": "json"}
        try:
            response = self.session.get(self.search_url, params=params, timeout=self.timeout)
            response.raise_for_status()
            docs = response.json().get("response", {}).get("docs", [])
        except (requests.RequestException, ValueError, TypeError):
            return []
        return [Video(str(d["identifier"]), str(d.get("title", d["identifier"])), self.name, year=_year(d.get("year"))) for d in docs if d.get("identifier")]

    def get_stream(self, video: Video) -> str | None:
        try:
            response = self.session.get(self.metadata_url.format(identifier=video.id), timeout=self.timeout)
            response.raise_for_status()
            files = response.json().get("files", [])
        except (requests.RequestException, ValueError, TypeError):
            return None
        candidates = [f for f in files if isinstance(f, dict) and _is_mp4(f)]
        if not candidates:
            return None
        selected = max(candidates, key=_quality)
        name = selected.get("name")
        return f"https://archive.org/download/{video.id}/{name}" if name else None


class InternetArchiveExtension(ProviderExtension):
    """Official Internet Archive search/metadata/file integration."""

    name = "Internet Archive"
    version = "2.0.0"
    content_types = ("movie", "public_domain", "openly_licensed")

    def __init__(self, session: requests.Session | None = None, timeout: float = 10.0):
        self.provider = InternetArchiveProvider(session=session, timeout=timeout)
        self.session = self.provider.session
        self.timeout = timeout

    def search(self, query: str) -> Sequence[ProviderMovie]:
        results = []
        for video in self.provider.search(query):
            results.append(ProviderMovie(video.id, video.title, self.name, year=video.year, metadata={"identifier": video.id}))
        return results

    def search_legal(self, query: str) -> Sequence[ProviderMovie]:
        """Return only items whose metadata declares a public/open licence.

        Internet Archive search documents do not consistently expose licence
        metadata, so each candidate is checked through the official metadata
        endpoint before it is shown by the Textual application.
        """
        legal = []
        # Metadata is checked through the official API; cap this pass so a
        # slow/unresponsive collection cannot make the terminal appear frozen.
        for movie in list(self.search(query))[:10]:
            data = self.metadata(movie.id)
            item_metadata = data.get("metadata", {}) if isinstance(data.get("metadata"), dict) else {}
            licence = _licence_text(item_metadata)
            if _is_legal_licence(licence):
                legal.append(ProviderMovie(movie.id, str(item_metadata.get("title") or movie.title), self.name,
                                           year=_year(item_metadata.get("year") or item_metadata.get("date")),
                                           overview=str(item_metadata.get("description") or ""),
                                           language=str(item_metadata.get("language") or ""),
                                           metadata={"item": data, "license": licence}))
        return legal

    def details(self, movie: ProviderMovie) -> ProviderMovie:
        data = self.metadata(movie.id)
        metadata = data.get("metadata", {}) if isinstance(data.get("metadata"), dict) else {}
        return ProviderMovie(movie.id, str(metadata.get("title") or movie.title), self.name, year=_year(metadata.get("year") or metadata.get("date")), overview=str(metadata.get("description") or ""), language=str(metadata.get("language") or ""), metadata={"item": data})

    def sources(self, movie: ProviderMovie) -> Sequence[PlaybackSource]:
        data = movie.metadata.get("item") if isinstance(movie.metadata.get("item"), dict) else self.metadata(movie.id)
        files = data.get("files", []) if isinstance(data, dict) else []
        candidates = [item for item in files if isinstance(item, dict) and _is_mp4(item) and item.get("name")]
        if not candidates:
            return []
        subtitles = [_download_url(movie.id, str(item["name"])) for item in files if isinstance(item, dict) and _is_subtitle(item) and item.get("name")]
        item_metadata = data.get("metadata", {}) if isinstance(data.get("metadata"), dict) else {}
        language = movie.language or str(item_metadata.get("language") or "")
        licence = _licence_text(item_metadata)
        return [PlaybackSource(f"internet-archive:{movie.id}:{index}", self.name, movie.title,
                               _download_url(movie.id, str(item["name"])), kind="public_domain",
                               quality=_quality_label(item), language=language, subtitles=subtitles,
                               authorized=True, playable=self._accessible(_download_url(movie.id, str(item["name"]))),
                               metadata={"identifier": movie.id, "license": licence})
                for index, item in enumerate(sorted(candidates, key=_quality, reverse=True))]

    def metadata(self, identifier: str) -> dict:
        try:
            response = self.session.get(f"https://archive.org/metadata/{quote(identifier, safe='')}", timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            return data if isinstance(data, dict) else {}
        except (requests.RequestException, ValueError, TypeError):
            return {}

    def healthcheck(self) -> tuple[bool, str]:
        try:
            response = self.session.get("https://archive.org/advancedsearch.php", params={"q": "collection:feature_films", "rows": 1, "fl[]": "identifier", "output": "json"}, timeout=self.timeout)
            response.raise_for_status()
            return True, "API reachable"
        except requests.RequestException as exc:
            return False, str(exc)

    def _accessible(self, url: str) -> bool:
        try:
            response = self.session.head(url, allow_redirects=True, timeout=self.timeout)
            return response.status_code in {200, 206}
        except (requests.RequestException, AttributeError):
            return False


def _quality(file_info: dict) -> tuple[int, int, int, str]:
    """Prefer real MP4s with the largest declared size/resolution."""
    name = str(file_info.get("name", ""))
    low_quality = "512kb" in name.lower() or "_64kb" in name.lower()
    return (int(not low_quality), int(file_info.get("height") or 0), int(file_info.get("size") or 0), name)


def _quality_label(file_info: dict) -> str:
    height = file_info.get("height")
    if height:
        return f"{height}p"
    return str(file_info.get("format") or "MP4")


def _download_url(identifier: str, name: str) -> str:
    return f"https://archive.org/download/{quote(identifier, safe='')}/{quote(name, safe='/')}"


def _is_subtitle(file_info: dict) -> bool:
    name = str(file_info.get("name", "")).lower()
    return Path(name).suffix in {".vtt", ".srt", ".ass", ".ssa"}


def _is_mp4(file_info: dict) -> bool:
    name = str(file_info.get("name", "")).lower()
    fmt = str(file_info.get("format", "")).lower()
    return name.endswith(".mp4") or "mpeg4" in fmt or fmt == "mp4"


def _year(value: object) -> int | None:
    try:
        return int(str(value)[:4]) if value else None
    except ValueError:
        return None


def _licence_text(metadata: dict) -> str:
    value = metadata.get("license") or metadata.get("licence") or metadata.get("rights") or ""
    if isinstance(value, list):
        return "; ".join(str(item) for item in value)
    return str(value)


def _is_legal_licence(value: str) -> bool:
    normalized = value.casefold()
    return any(marker in normalized for marker in (
        "public domain", "creative commons", "creativecommons.org", "cc0", "cc-by", "cc by",
    ))
