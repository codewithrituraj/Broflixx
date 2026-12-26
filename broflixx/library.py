import os
from pathlib import Path

from broflixx.database import Database
from broflixx.models import Video
from broflixx.storage import config_dir


VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".mpg", ".mpeg"}


class MovieLibrary:
    def __init__(self, database: Database | None = None):
        self.database = database or Database(config_dir() / "library.sqlite3")

    def add_video(self, video: Video, *, file_path: str | None = None, favorite: bool | None = None) -> None:
        self.database.upsert({"key": f"{video.provider}:{video.id}", "title": video.title, "provider": video.provider,
                              "video_id": video.id, "url": video.url, "year": video.year, "description": video.description,
                              "file_path": file_path}, favorite=favorite)

    def scan(self, folders: list[Path]) -> list[Video]:
        found = []
        for folder in folders:
            if not folder.exists():
                continue
            for path in folder.rglob("*"):
                if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS:
                    video = Video(str(path), path.stem, "Local", url=str(path), metadata={"file_path": str(path)})
                    self.add_video(video, file_path=str(path))
                    found.append(video)
        return found

    def record_playback(self, video: Video, position: float = 0) -> None:
        self.add_video(video, file_path=video.metadata.get("file_path") if video.metadata else None)
        self.database.add_history(f"{video.provider}:{video.id}", position)

    @staticmethod
    def default_folders() -> list[Path]:
        if os.name == "nt":
            return [Path.home() / "Videos"]
        return [Path.home() / "Movies", Path.home() / "Videos"]
