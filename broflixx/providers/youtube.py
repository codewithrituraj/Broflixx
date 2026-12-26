from collections.abc import Sequence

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
