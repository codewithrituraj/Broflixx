from collections.abc import Sequence

import requests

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
