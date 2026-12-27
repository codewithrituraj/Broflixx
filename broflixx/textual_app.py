"""Textual terminal interface for legal Internet Archive movie browsing."""

from __future__ import annotations

import os
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Input, Label, ListItem, ListView, Select, Static
try:  # Textual renamed this decorator across releases.
    from textual import work
except ImportError:  # Older Textual releases expose it as `worker`.
    from textual.worker import worker as work

from broflixx.extension import PlaybackSource, ProviderMovie
from broflixx.config import load_settings, save_settings
from broflixx.env import load_environment
from broflixx.library import MovieLibrary
from broflixx.models import Movie, Video
from broflixx.movie_api import MovieAPIError, TMDBClient
from broflixx.playback import INSTALL, play_source_with_player
from broflixx.players import detect_players
from broflixx.providers.archive import InternetArchiveExtension


NOTICE = "Legal sources only: Internet Archive public-domain/Creative Commons films."


@dataclass(slots=True)
class SearchItem:
    title: str
    subtitle: str
    value: ProviderMovie | Movie
    archive: bool


class MovieRow(ListItem):
    def __init__(self, item: SearchItem) -> None:
        super().__init__(Label(f"{item.title}\n[dim]{item.subtitle}[/dim]"))
        self.search_item = item


class BroflixxApp(App[None]):
    """Keyboard-friendly Textual movie browser."""

    TITLE = "Broflixx — Legal Movie Browser"
    CSS = """
    Screen { layout: vertical; }
    #searchbar { height: 3; margin: 0 1; }
    #query { width: 1fr; }
    #body { height: 1fr; }
    #results-pane { width: 42%; border: round $primary; margin: 0 0 0 1; }
    #detail-pane { width: 58%; border: round $accent; margin: 0 1; padding: 1; }
    #results { height: 1fr; }
    #detail { height: 1fr; overflow-y: auto; }
    #status { height: auto; color: $warning; margin: 0 1; }
    #controls { height: auto; margin-top: 1; }
    Select { width: 1fr; margin-right: 1; }
    Button { margin-right: 1; }
    .hint { color: $text-muted; margin: 0 1; }
    """
    BINDINGS = [("q", "quit", "Quit"), ("/", "focus_search", "Search")]

    def __init__(self) -> None:
        super().__init__()
        self.archive = InternetArchiveExtension()
        self.tmdb = TMDBClient()
        self.items: list[SearchItem] = []
        self.sources: list[PlaybackSource] = []
        self.selected: ProviderMovie | Movie | None = None
        self.legal_url = ""
        self.settings = load_settings()
        self.library = MovieLibrary()

    def compose(self) -> ComposeResult:
        yield Header(show_clock=False)
        with Horizontal(id="searchbar"):
            yield Input(placeholder="Search Internet Archive films…", id="query")
            yield Button("Search", id="search")
            yield Button("History", id="history")
            yield Button("Favourites", id="favourites")
            yield Button("Settings", id="settings")
        yield Label(NOTICE, classes="hint")
        yield Static(id="status")
        yield Label(self.configuration_status(), classes="hint")
        with Horizontal(id="body"):
            with Vertical(id="results-pane"):
                yield Label("Search results")
                yield ListView(id="results")
            with Vertical(id="detail-pane"):
                yield Static("Select a movie to see details.", id="detail")
                with Horizontal(id="controls"):
                    yield Select([], prompt="Player", id="player", allow_blank=True)
                    yield Select([], prompt="Video quality", id="quality", allow_blank=True)
                    yield Select([], prompt="Subtitle", id="subtitle", allow_blank=True)
                with Horizontal(id="actions"):
                    yield Button("Play selected", id="play", variant="success", disabled=True)
                    yield Button("Add favourite", id="favourite", disabled=True)
                    yield Button("Open legal link", id="open-legal", disabled=True)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#query", Input).focus()
        player_options = [("Auto", "auto")] + [(player.name, player.name) for player in detect_players()]
        player_select = self.query_one("#player", Select)
        player_select.set_options(player_options)
        valid_values = {value for _, value in player_options}
        player_select.value = self.settings.player if self.settings.player in valid_values else "auto"
        self.set_status("Enter a movie title and press Search or Return.")

    @staticmethod
    def configuration_status() -> str:
        tmdb = "configured" if os.getenv("TMDB_API_KEY") else "not configured"
        youtube = "configured" if os.getenv("YOUTUBE_API_KEY") else "not configured"
        return f"TMDB API: {tmdb}   •   YouTube API: {youtube}"

    def action_focus_search(self) -> None:
        self.query_one("#query", Input).focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "query":
            self.start_search(event.value.strip())

    def on_button_pressed(self, event: Button.Pressed) -> None:
        action = event.button.id
        if action == "search":
            self.start_search(self.query_one("#query", Input).value.strip())
        elif action == "play":
            self.play_selected()
        elif action == "favourite":
            self.add_favourite()
        elif action == "history":
            self.show_saved("Watch history", self.library.database.history())
        elif action == "favourites":
            self.show_saved("Favourites", self.library.database.list_movies(favorites=True))
        elif action == "open-legal":
            self.open_legal_link()
        elif action == "settings":
            self.show_settings()

    @work(thread=True, exclusive=True)
    def start_search(self, query: str) -> None:
        query = query.lstrip("/").strip()
        if not query:
            self.call_from_thread(self.set_status, "Type a movie title first.")
            return
        self.call_from_thread(self.set_status, f"Searching legal Internet Archive items for {query!r}…")
        archive_error = ""
        try:
            archive_movies = list(self.archive.search_legal(query))
        except Exception as exc:
            archive_movies = []
            archive_error = f"Internet Archive search failed: {exc}"
        items = [SearchItem(movie.title, _archive_subtitle(movie), movie, True) for movie in archive_movies]
        if not items:
            items = self.tmdb_fallback(query)
        self.call_from_thread(self.show_results, items, query, archive_error)

    def tmdb_fallback(self, query: str) -> list[SearchItem]:
        if not self.tmdb.configured:
            return []
        try:
            movies = list(self.tmdb.search(query))[:8]
        except MovieAPIError:
            return []
        result: list[SearchItem] = []
        for movie in movies:
            try:
                options = self.tmdb.india_watch_options(movie.id)
            except MovieAPIError:
                options = []
            movie.metadata["india_watch_options"] = options
            result.append(SearchItem(movie.title, f"TMDB fallback • {movie.release_date[:4] or 'year unknown'}", movie, False))
        return result

    def show_results(self, items: list[SearchItem], query: str, archive_error: str = "") -> None:
        self.items = items
        results = self.query_one("#results", ListView)
        results.clear()
        for item in items:
            results.append(MovieRow(item))
        if items:
            self.set_status(f"{len(items)} result(s) for {query}. Select one.")
        elif archive_error:
            self.set_status(archive_error)
        elif self.tmdb.configured:
            self.set_status("No legal Internet Archive film found and TMDB returned no matches.")
        else:
            self.set_status("No legal archive film found. Set TMDB_API_KEY for India availability fallback.")

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = getattr(event.item, "search_item", None)
        if item is None:
            return
        self.selected = item.value
        if item.archive:
            self.load_archive_details(item.value)  # type: ignore[arg-type]
        else:
            self.show_tmdb_details(item.value)  # type: ignore[arg-type]

    @work(thread=True, exclusive=True)
    def load_archive_details(self, movie: ProviderMovie) -> None:
        self.call_from_thread(self.set_status, "Loading metadata, video qualities and subtitles…")
        detailed = self.archive.details(movie)
        sources = [source for source in self.archive.sources(detailed) if source.authorized]
        self.call_from_thread(self.show_archive_details, detailed, sources)

    def show_archive_details(self, movie: ProviderMovie, sources: list[PlaybackSource]) -> None:
        self.selected = movie
        self.legal_url = ""
        self.sources = sources
        licence = str(movie.metadata.get("license") or _item_license(movie) or "Public Domain/Creative Commons")
        self.query_one("#detail", Static).update(
            f"[bold]{movie.title}[/bold]\n\nYear: {movie.year or 'Unknown'}\nLanguage: {movie.language or 'Unknown'}\n"
            f"License: {licence}\n\n{movie.overview or 'No description available.'}\n\n"
            f"{len(sources)} authorized video quality option(s) found."
        )
        self.set_source_options(sources)
        self.set_status("Choose a quality and optional subtitle, then select Play.")

    def show_tmdb_details(self, movie: Movie) -> None:
        self.legal_url = ""
        self.sources = []
        options = movie.metadata.get("india_watch_options", [])
        self.legal_url = next((str(item.get("link")) for item in options if isinstance(item, dict) and item.get("link")), "")
        lines = [f"[bold]{movie.title}[/bold]", "", f"Release: {movie.release_date[:4] or 'Unknown'}", "", movie.overview or "No description available.", "", "[bold]Legal viewing options in India[/bold]"]
        if options:
            lines.extend(f"• {item['name']} ({item['type']})" for item in options if isinstance(item, dict))
            lines.append("\nProvider links are supplied by TMDB and JustWatch.")
            lines.append("Use ‘Open legal link’ to view the authorized availability page in your browser.")
        else:
            lines.append("No India availability was reported by TMDB/JustWatch.")
        self.query_one("#detail", Static).update("\n".join(lines))
        self.set_source_options([])
        self.query_one("#favourite", Button).disabled = False
        self.query_one("#play", Button).disabled = True
        self.query_one("#open-legal", Button).disabled = not bool(self.legal_url)

    def set_source_options(self, sources: list[PlaybackSource]) -> None:
        quality = self.query_one("#quality", Select)
        subtitle = self.query_one("#subtitle", Select)
        quality.set_options([(f"{s.quality} • {'playable' if s.playable else 'unavailable'}", s.source_id) for s in sources])
        subtitle_urls = [(Path(url.split("?")[0]).name or "subtitle", url) for source in sources for url in source.subtitles]
        subtitle.set_options(subtitle_urls)
        self.query_one("#play", Button).disabled = not any(source.playable for source in sources)
        self.query_one("#favourite", Button).disabled = self.selected is None
        self.query_one("#open-legal", Button).disabled = not bool(self.legal_url)

    def open_legal_link(self) -> None:
        if not self.legal_url.startswith(("https://", "http://")):
            self.set_status("No authorized India availability link was reported for this movie.")
            return
        if webbrowser.open(self.legal_url):
            self.set_status("Opened the legal TMDB/JustWatch availability page in your browser.")
        else:
            self.set_status(f"Open this legal availability page manually: {self.legal_url}")

    def play_selected(self) -> None:
        source_id = self.query_one("#quality", Select).value
        source = next((source for source in self.sources if source.source_id == source_id), None)
        if source is None or not source.playable:
            self.set_status("No playable video is selected. Choose an available quality.")
            return
        subtitle = self.query_one("#subtitle", Select).value
        subtitle_url = subtitle if isinstance(subtitle, str) and subtitle != Select.BLANK else None
        try:
            player_value = self.query_one("#player", Select).value
            player_name = player_value if isinstance(player_value, str) and player_value != Select.BLANK else "auto"
            self.settings.player = player_name
            save_settings(self.settings)
            code = play_source_with_player(source, player=player_name, window=True, subtitle=subtitle_url)
        except FileNotFoundError:
            self.set_status("No selected media player is installed. " + " | ".join(f"{platform}: {command}" for platform, command in INSTALL.items()))
            return
        except ValueError as exc:
            self.set_status(str(exc))
            return
        video = Video(source.source_id, source.title, source.provider, url=source.url, metadata={"file_path": source.url})
        self.library.record_playback(video)
        self.set_status(f"mpv finished with exit code {code}. Watch history updated.")

    def add_favourite(self) -> None:
        if isinstance(self.selected, ProviderMovie):
            movie = self.selected
            video = Video(movie.id, movie.title, movie.provider, year=movie.year, description=movie.overview)
        elif isinstance(self.selected, Movie):
            movie = self.selected
            video = Video(movie.id, movie.title, "TMDB", year=_year(movie.release_date), description=movie.overview)
        else:
            self.set_status("Select a movie first.")
            return
        self.library.add_video(video, favorite=True)
        self.set_status(f"Added {video.title} to favourites.")

    def show_settings(self) -> None:
        self.query_one("#detail", Static).update(
            "[bold]Settings[/bold]\n\n"
            f"Player: {self.settings.player}\nResolution preference: {self.settings.resolution}\n"
            f"Subtitle language: {self.settings.subtitle_language or 'any'}\nTheme: {self.settings.theme}\n"
            f"Download directory: {self.settings.download_dir or 'system default'}\n\n"
            "Choose a player below; it is saved when you play a source."
        )
        self.set_status("Settings are stored locally in Broflixx configuration.")

    def show_saved(self, title: str, rows: list[Any]) -> None:
        self.set_status(f"{title}: {len(rows)} saved item(s).")
        detail = self.query_one("#detail", Static)
        if not rows:
            detail.update(f"[bold]{title}[/bold]\n\nNothing saved yet.")
            return
        detail.update(f"[bold]{title}[/bold]\n\n" + "\n".join(f"• {row['title']} — {row['provider']}" for row in rows))

    def set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)


def _archive_subtitle(movie: ProviderMovie) -> str:
    return f"Internet Archive • {movie.year or 'year unknown'} • public/open licence"


def _item_license(movie: ProviderMovie) -> str:
    item = movie.metadata.get("item", {})
    metadata = item.get("metadata", {}) if isinstance(item, dict) else {}
    return str(metadata.get("license") or metadata.get("rights") or "") if isinstance(metadata, dict) else ""


def _year(value: str) -> int | None:
    try:
        return int(value[:4]) if value else None
    except ValueError:
        return None


def run() -> None:
    load_environment()
    BroflixxApp().run()


if __name__ == "__main__":
    run()
