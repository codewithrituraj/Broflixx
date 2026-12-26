from dataclasses import dataclass, field


@dataclass(slots=True)
class Video:
    """A playable video returned by a provider."""

    id: str
    title: str
    provider: str
    url: str | None = None
    year: int | None = None
    description: str = ""
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True)
class Movie:
    """Metadata for a movie, independent of where it can be watched."""

    id: str
    title: str
    overview: str = ""
    release_date: str = ""
    rating: float | None = None
    genres: list[str] = field(default_factory=list)
    language: str = ""
    poster_path: str | None = None
    source: str = "TMDB"
    metadata: dict[str, object] = field(default_factory=dict)
