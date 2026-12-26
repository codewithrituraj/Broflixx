from abc import ABC, abstractmethod
from collections.abc import Sequence

from broflixx.models import Video


class Provider(ABC):
    """Interface implemented by every video source."""

    name = "unknown"

    @abstractmethod
    def search(self, query: str) -> Sequence[Video]:
        raise NotImplementedError

    @abstractmethod
    def get_stream(self, video: Video) -> str | None:
        raise NotImplementedError
