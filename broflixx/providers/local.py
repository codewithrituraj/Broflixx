from collections.abc import Sequence
from pathlib import Path

from broflixx.extension import PlaybackSource, ProviderExtension, ProviderMovie
from broflixx.library import VIDEO_EXTENSIONS


class LocalFilesExtension(ProviderExtension):
    name = "Local files"
    version = "1.0.0"
    content_types = ("movie", "local_file")

    def __init__(self, folders: list[Path] | None = None):
        self.folders = folders or self._default_folders()

    def search(self, query: str) -> Sequence[ProviderMovie]:
        needle = query.casefold().strip()
        results = []
        for folder in self.folders:
            if not folder.exists():
                continue
            for path in folder.rglob("*"):
                if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS and needle in path.stem.casefold():
                    results.append(ProviderMovie(str(path), path.stem, self.name, metadata={"path": str(path)}))
        return results

    def sources(self, movie: ProviderMovie) -> Sequence[PlaybackSource]:
        path = str(movie.metadata.get("path", movie.id))
        return [PlaybackSource(f"local:{movie.id}", self.name, movie.title, path, kind="local_file", authorized=True, playable=Path(path).is_file())]

    @staticmethod
    def _default_folders() -> list[Path]:
        return [Path.home() / "Movies", Path.home() / "Videos"]
