from collections.abc import Sequence
import os

import requests

from broflixx.extension import PlaybackSource, ProviderExtension, ProviderMovie
from broflixx.models import Video
from broflixx.providers.base import Provider


class DailymotionProvider(Provider):
    name = "Dailymotion"
    api_url = "https://api.dailymotion.com/videos"

    def __init__(self, session: requests.Session | None = None, timeout: float = 10.0):
        self.session = session or requests.Session()
        self.timeout = timeout

    def search(self, query: str) -> Sequence[Video]:
        try:
            response = self.session.get(self.api_url, params={"search": query, "fields": "id,title,url", "limit": 10}, timeout=self.timeout)
            response.raise_for_status()
            data = response.json().get("list", [])
        except (requests.RequestException, ValueError, TypeError):
            return []
        return [Video(str(item["id"]), item.get("title", "Untitled"), self.name, url=item.get("url")) for item in data if item.get("id")]

    def get_stream(self, video: Video) -> str | None:
        return video.url or f"https://www.dailymotion.com/video/{video.id}"


class DailymotionExtension(ProviderExtension):
    """Dailymotion Platform API integration for public metadata and links."""

    name = "Dailymotion"
    version = "2.0.0"
    content_types = ("movie", "video", "authorized_link")
    api_url = "https://api.dailymotion.com"

    def __init__(self, token: str | None = None, api_key: str | None = None, session: requests.Session | None = None, timeout: float = 10.0):
        self.token = token or os.getenv("DAILYMOTION_ACCESS_TOKEN")
        self.api_key = api_key or os.getenv("DAILYMOTION_API_KEY")
        self.session = session or requests.Session()
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _get(self, path: str, **params: object) -> dict:
        if self.api_key:
            params["key"] = self.api_key
        if not self.api_key and not self.token:
            raise RuntimeError("DAILYMOTION_API_KEY or DAILYMOTION_ACCESS_TOKEN is not configured")
        response = self.session.get(f"{self.api_url}{path}", params=params, headers=self._headers(), timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("Dailymotion response was invalid")
        return data

    def search(self, query: str) -> Sequence[ProviderMovie]:
        data = self._get("/videos", search=query, fields="id,title,url,language,thumbnail,duration", limit=10)
        return [self._map(item) for item in data.get("list", []) if item.get("id")]

    def _map(self, item: dict) -> ProviderMovie:
        return ProviderMovie(str(item.get("id")), str(item.get("title") or "Untitled"), self.name, language=str(item.get("language") or ""), external_ids={"dailymotion": str(item.get("id"))}, metadata={"url": item.get("url") or f"https://www.dailymotion.com/video/{item.get('id')}", "thumbnail": item.get("thumbnail"), "duration": item.get("duration"), "owner": item.get("owner")})

    def details(self, movie: ProviderMovie) -> ProviderMovie:
        data = self._get(f"/video/{movie.id}", fields="id,title,url,language,thumbnail,duration,embedding,visibility,geo_restriction")
        if data:
            mapped = self._map(data)
            movie.metadata.update(mapped.metadata)
            movie.language = mapped.language
            movie.title = mapped.title
        return movie

    def sources(self, movie: ProviderMovie) -> Sequence[PlaybackSource]:
        url = str(movie.metadata.get("url") or f"https://www.dailymotion.com/video/{movie.id}")
        available = self._accessible(url)
        return [PlaybackSource(f"dailymotion:{movie.id}", self.name, movie.title, url, kind="official_link", language=movie.language, authorized=False, playable=False, metadata={"available": available, "note": "Dailymotion API returned an official page URL; no direct MPV stream was exposed."})]

    def healthcheck(self) -> tuple[bool, str]:
        try:
            self._get("/videos", fields="id", limit=1)
            return True, "API reachable"
        except (requests.RequestException, RuntimeError, ValueError) as exc:
            return False, str(exc)

    def _accessible(self, url: str) -> bool:
        try:
            response = self.session.head(url, allow_redirects=True, timeout=self.timeout)
            return response.status_code in {200, 206}
        except (requests.RequestException, AttributeError):
            return False
