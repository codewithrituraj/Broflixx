"""Public contract for trusted Broflixx provider extensions."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from collections.abc import Sequence


@dataclass(slots=True)
class PlaybackSource:
    source_id: str
    provider: str
    title: str
    url: str
    kind: str = "authorized_third_party"
    quality: str = "unknown"
    language: str = ""
    subtitles: list[str] = field(default_factory=list)
    authorized: bool = False
    playable: bool = False
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True)
class ProviderMovie:
    id: str
    title: str
    provider: str
    year: int | None = None
    overview: str = ""
    language: str = ""
    external_ids: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, object] = field(default_factory=dict)


class ProviderExtension(ABC):
    """Extension interface. Implementors must only return legal/authorized sources."""

    name = "unknown"
    version = "1.0.0"
    content_types: tuple[str, ...] = ("movie",)
    enabled_by_default = True

    @abstractmethod
    def search(self, query: str) -> Sequence[ProviderMovie]:
        raise NotImplementedError

    def details(self, movie: ProviderMovie) -> ProviderMovie:
        return movie

    def healthcheck(self) -> tuple[bool, str]:
        """Return connectivity/status information for diagnostics."""
        return True, "ready"

    @abstractmethod
    def sources(self, movie: ProviderMovie) -> Sequence[PlaybackSource]:
        raise NotImplementedError
