"""Official movie metadata integrations."""

import os
from collections.abc import Sequence

import requests

from broflixx.models import Movie


class MovieAPIError(RuntimeError):
    pass


class TMDBClient:
    base_url = "https://api.themoviedb.org/3"
    image_url = "https://image.tmdb.org/t/p/w500"

    def __init__(self, api_key: str | None = None, session: requests.Session | None = None, timeout: float = 10.0):
        self.api_key = api_key or os.getenv("TMDB_API_KEY")
        self.session = session or requests.Session()
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _get(self, path: str, **params: object) -> dict:
        if not self.api_key:
            raise MovieAPIError("TMDB_API_KEY is not configured")
        params.update({"api_key": self.api_key, "include_adult": "false"})
        try:
            response = self.session.get(f"{self.base_url}{path}", params=params, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise MovieAPIError(f"Movie metadata request failed: {exc}") from exc
        if not isinstance(data, dict):
            raise MovieAPIError("Movie metadata response was invalid")
        return data

    def search(self, query: str, page: int = 1, language: str = "en-US") -> Sequence[Movie]:
        data = self._get("/search/movie", query=query, page=page, language=language)
        return [_movie_from_tmdb(item) for item in data.get("results", []) if item.get("id") and item.get("title")]

    def popular(self, page: int = 1, language: str = "en-US") -> Sequence[Movie]:
        return self._results("/movie/popular", page, language)

    def trending(self, window: str = "week", language: str = "en-US") -> Sequence[Movie]:
        data = self._get(f"/trending/movie/{window}", language=language)
        return [_movie_from_tmdb(item) for item in data.get("results", []) if item.get("id")]

    def discover(self, *, genre: int | None = None, year: int | None = None, language: str = "en-US", page: int = 1) -> Sequence[Movie]:
        params: dict[str, object] = {"sort_by": "popularity.desc", "page": page, "language": language}
        if genre is not None:
            params["with_genres"] = genre
        if year is not None:
            params["primary_release_year"] = year
        return [_movie_from_tmdb(item) for item in self._get("/discover/movie", **params).get("results", []) if item.get("id")]

    def genres(self, language: str = "en-US") -> dict[str, int]:
        data = self._get("/genre/movie/list", language=language)
        return {str(item["name"]).lower(): int(item["id"]) for item in data.get("genres", []) if item.get("name") and item.get("id")}

    def details(self, movie_id: str, language: str = "en-US") -> Movie:
        return _movie_from_tmdb(self._get(f"/movie/{movie_id}", language=language), detailed=True)

    def india_watch_options(self, movie_id: str) -> list[dict[str, str]]:
        """Return TMDB's India provider links, which are powered by JustWatch."""
        data = self._get(f"/movie/{movie_id}/watch/providers")
        india = data.get("results", {}).get("IN", {})
        options: list[dict[str, str]] = []
        for group in ("flatrate", "rent", "buy", "ads", "free"):
            for provider in india.get(group, []) if isinstance(india, dict) else []:
                if isinstance(provider, dict) and provider.get("provider_name"):
                    options.append({"name": str(provider["provider_name"]), "type": group, "link": str(india.get("link", ""))})
        return options

    def _results(self, path: str, page: int, language: str) -> Sequence[Movie]:
        return [_movie_from_tmdb(item) for item in self._get(path, page=page, language=language).get("results", []) if item.get("id")]


def _movie_from_tmdb(item: dict, detailed: bool = False) -> Movie:
    genres = item.get("genres", []) if detailed else []
    return Movie(
        id=str(item.get("id", "")),
        title=str(item.get("title") or item.get("original_title") or "Untitled"),
        overview=str(item.get("overview") or ""),
        release_date=str(item.get("release_date") or ""),
        rating=float(item["vote_average"]) if item.get("vote_average") is not None else None,
        genres=[str(g.get("name")) for g in genres if isinstance(g, dict) and g.get("name")],
        language=str(item.get("original_language") or ""),
        poster_path=f"{TMDBClient.image_url}{item['poster_path']}" if item.get("poster_path") else None,
        metadata=item,
    )
