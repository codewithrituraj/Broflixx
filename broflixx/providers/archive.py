from collections.abc import Sequence

import requests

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


def _quality(file_info: dict) -> tuple[int, int, int, str]:
    """Prefer real MP4s with the largest declared size/resolution."""
    name = str(file_info.get("name", ""))
    low_quality = "512kb" in name.lower() or "_64kb" in name.lower()
    return (int(not low_quality), int(file_info.get("height") or 0), int(file_info.get("size") or 0), name)


def _is_mp4(file_info: dict) -> bool:
    name = str(file_info.get("name", "")).lower()
    fmt = str(file_info.get("format", "")).lower()
    return name.endswith(".mp4") or "mpeg4" in fmt or fmt == "mp4"


def _year(value: object) -> int | None:
    try:
        return int(str(value)[:4]) if value else None
    except ValueError:
        return None
