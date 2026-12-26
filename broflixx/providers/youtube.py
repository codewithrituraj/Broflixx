from collections.abc import Sequence
import os

import requests

from broflixx.extension import PlaybackSource, ProviderExtension, ProviderMovie
from broflixx.models import Video
from broflixx.providers.base import Provider


class YouTubeProvider(Provider):
    name = "YouTube"

    def search(self, query: str) -> Sequence[Video]:
        try:
            from yt_dlp import YoutubeDL
            with YoutubeDL({"quiet": True, "skip_download": True, "extract_flat": True}) as ydl:
                data = ydl.extract_info(f"ytsearch10:{query}", download=False)
            return [Video(str(e["id"]), e.get("title", "Untitled"), self.name, url=e.get("url")) for e in (data or {}).get("entries", []) if e]
        except Exception:
            return []

    def get_stream(self, video: Video) -> str | None:
        return video.url or f"https://www.youtube.com/watch?v={video.id}"


class YouTubeExtension(ProviderExtension):
    """YouTube Data API metadata integration with explicit link-only playback."""

    name = "YouTube"
    version = "2.0.0"
    content_types = ("movie", "official_video", "authorized_link")
    api_url = "https://www.googleapis.com/youtube/v3"

    def __init__(self, api_key: str | None = None, session: requests.Session | None = None, timeout: float = 10.0):
        self.api_key = api_key or os.getenv("YOUTUBE_API_KEY")
        self.session = session or requests.Session()
        self.timeout = timeout
        self.authorized_channels = {item.strip() for item in os.getenv("YOUTUBE_AUTHORIZED_CHANNEL_IDS", "").split(",") if item.strip()}

    def _get(self, path: str, **params: object) -> dict:
        if not self.api_key:
            raise RuntimeError("YOUTUBE_API_KEY is not configured")
        params["key"] = self.api_key
        response = self.session.get(f"{self.api_url}{path}", params=params, timeout=self.timeout)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise ValueError("YouTube response was invalid")
        return data

    def search(self, query: str) -> Sequence[ProviderMovie]:
        data = self._get("/search", part="snippet", q=query, type="video", maxResults=10, safeSearch="strict", videoEmbeddable="true")
        return [self._map_search(item) for item in data.get("items", []) if item.get("id", {}).get("videoId")]

    def _map_search(self, item: dict) -> ProviderMovie:
        snippet = item.get("snippet", {})
        video_id = str(item.get("id", {}).get("videoId", ""))
        return ProviderMovie(video_id, str(snippet.get("title") or "Untitled"), self.name, overview=str(snippet.get("description") or ""), language=str(snippet.get("defaultAudioLanguage") or ""), external_ids={"youtube": video_id}, metadata={"channel_id": str(snippet.get("channelId") or ""), "channel_title": str(snippet.get("channelTitle") or ""), "published_at": str(snippet.get("publishedAt") or "")})

    def details(self, movie: ProviderMovie) -> ProviderMovie:
        data = self._get("/videos", part="snippet,contentDetails,status", id=movie.id)
        item = (data.get("items") or [None])[0]
        if not item:
            return movie
        snippet = item.get("snippet", {})
        movie.overview = str(snippet.get("description") or movie.overview)
        movie.language = str(snippet.get("defaultAudioLanguage") or movie.language)
        movie.metadata.update({"channel_id": str(snippet.get("channelId") or movie.metadata.get("channel_id", "")), "caption": item.get("contentDetails", {}).get("caption"), "definition": item.get("contentDetails", {}).get("definition"), "privacy": item.get("status", {}).get("privacyStatus")})
        return movie

    def sources(self, movie: ProviderMovie) -> Sequence[PlaybackSource]:
        channel_id = str(movie.metadata.get("channel_id", ""))
        authorized = channel_id in self.authorized_channels
        return [PlaybackSource(f"youtube:{movie.id}", self.name, movie.title, f"https://www.youtube.com/watch?v={movie.id}", kind="official_link", quality=str(movie.metadata.get("definition") or "unknown"), language=movie.language, authorized=authorized, playable=False, metadata={"channel_id": channel_id, "channel_title": movie.metadata.get("channel_title", ""), "note": "Official YouTube page; Data API does not provide a direct MPV stream."})]

    def healthcheck(self) -> tuple[bool, str]:
        if not self.api_key:
            return False, "YOUTUBE_API_KEY is not configured"
        try:
            self._get("/search", part="snippet", q="Interstellar", type="video", maxResults=1)
            return True, "API reachable"
        except (requests.RequestException, RuntimeError, ValueError) as exc:
            return False, str(exc)
