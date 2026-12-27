import logging
from pathlib import Path

import requests
import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from broflixx.extension import PlaybackSource
from broflixx.config import load_settings
from broflixx.downloads import download_source
from broflixx.env import load_environment
from broflixx.library import MovieLibrary
from broflixx.models import Movie, Video
from broflixx.movie_api import MovieAPIError, TMDBClient
from broflixx.playback import INSTALL, open_source, play, play_source
from broflixx.players import detect_players
from broflixx.playlists import parse_m3u
from broflixx.provider_manager import ProviderManager
from broflixx.storage import Library

app = typer.Typer(add_completion=False, help="Universal legal movie discovery and terminal playback.")
providers_app = typer.Typer(add_completion=False, help="Manage trusted and installed provider extensions.")
app.add_typer(providers_app, name="providers")
console = Console()
NOTICE = "Use only official or legal sources. Do not scrape piracy sites or bypass DRM."


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context) -> None:
    load_environment()
    logging.basicConfig(level=logging.WARNING)
    if ctx.invoked_subcommand is None:
        console.print(Panel.fit("[bold cyan]Broflixx[/bold cyan]\nUniversal Movie Discovery & Terminal Playback\n\n" + NOTICE))
        console.print("[bold]Commands[/bold]")
        console.print("  search, sources, play-source, providers, trending, popular, browse, info, play, library, history, watchlist, favorites")
        if not TMDBClient().configured:
            console.print("[yellow]Tip:[/yellow] set TMDB_API_KEY for broad movie metadata discovery.")


@app.command()
def search(query: str, page: int = typer.Option(1, min=1), window: bool = typer.Option(False, "--window")) -> None:
    """Search movie metadata and legal/authorized playable sources."""
    movies = _tmdb_call(lambda api: api.search(query, page=page))
    _show_movies(movies, f"Search: {query}")
    _search_sources(query, window=window)


@app.command()
def sources(query: str) -> None:
    """List validated sources from enabled providers and cache their IDs."""
    _show_sources(ProviderManager().sources(query), "Sources")


@app.command("play-source")
def play_source_command(source_id: str, window: bool = typer.Option(True, "--window/--terminal"), subtitle: str | None = typer.Option(None, "--subtitle")) -> None:
    """Play a source ID previously shown by `broflixx sources`."""
    source = ProviderManager().get_cached_source(source_id)
    if source is None:
        console.print("[red]Source ID is missing, expired, or invalid.[/red] Run `broflixx sources <query>` first.")
        raise typer.Exit(1)
    if not source.playable:
        console.print(f"[yellow]This source is an external link, not an MPV stream.[/yellow] Open it with `broflixx open-source {source_id}`.")
        raise typer.Exit(1)
    try:
        code = play_source(source, window=window, subtitle=subtitle)
        if code:
            console.print(f"mpv exited with code {code}")
    except (FileNotFoundError, ValueError) as exc:
        console.print(f"[red]{exc}[/red]")
        if isinstance(exc, FileNotFoundError):
            _mpv_help()


@app.command("open-source")
def open_source_command(source_id: str) -> None:
    """Open a non-playable official provider link in the default browser."""
    source = ProviderManager().get_cached_source(source_id)
    if source is None:
        console.print("[red]Source ID is missing, expired, or invalid.[/red] Run `broflixx sources <query>` first.")
        raise typer.Exit(1)
    try:
        open_source(source)
        console.print(f"Opened official link: {source.url}")
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)


@providers_app.callback(invoke_without_command=True)
def providers(ctx: typer.Context) -> None:
    """List provider extension status when no subcommand is supplied."""
    if ctx.invoked_subcommand is None:
        _show_provider_status(ProviderManager())


@providers_app.command("list")
def providers_list() -> None:
    """List discovered provider extensions and status."""
    _show_provider_status(ProviderManager())


@providers_app.command("enable")
def providers_enable(provider_id: str) -> None:
    """Enable a discovered provider by ID."""
    manager = ProviderManager()
    if not manager.set_enabled(provider_id, True):
        console.print(f"[red]Unknown provider:[/red] {provider_id}")
        raise typer.Exit(1)
    console.print(f"Enabled provider: {provider_id}")


@providers_app.command("disable")
def providers_disable(provider_id: str) -> None:
    """Disable a provider by ID."""
    manager = ProviderManager()
    if not manager.set_enabled(provider_id, False):
        console.print(f"[red]Unknown provider:[/red] {provider_id}")
        raise typer.Exit(1)
    console.print(f"Disabled provider: {provider_id}")


@providers_app.command("test")
def providers_test() -> None:
    """Test enabled provider connectivity and report response time."""
    rows = ProviderManager().test()
    table = Table("ID", "Provider", "Result", "Time", "Message")
    for row in rows:
        table.add_row(str(row["id"]), str(row["name"]), "OK" if row["ok"] else "FAILED", f"{row['milliseconds']} ms", str(row["message"]))
    console.print(table if rows else "No enabled providers.")


@app.command()
def trending(window: str = typer.Option("week", help="week or day")) -> None:
    """Browse trending movies."""
    _show_movies(_tmdb_call(lambda api: api.trending(window)), f"Trending this {window}")


@app.command()
def popular() -> None:
    """Browse popular movies."""
    _show_movies(_tmdb_call(lambda api: api.popular()), "Popular movies")


@app.command()
def browse(genre: str | None = typer.Option(None), year: int | None = typer.Option(None), language: str = typer.Option("en-US")) -> None:
    """Browse by genre, release year, or language/region."""
    def load(api: TMDBClient):
        genre_id = api.genres(language).get(genre.lower()) if genre else None
        return api.discover(genre=genre_id, year=year, language=language)
    _show_movies(_tmdb_call(load), "Browse" + (f" — {genre}" if genre else ""))


@app.command()
def info(movie_id: str) -> None:
    """Show full details for a TMDB movie ID."""
    try:
        movie = TMDBClient().details(movie_id)
    except MovieAPIError as exc:
        console.print(f"[red]{exc}[/red]")
        return
    console.print(Panel(f"[bold]{movie.title}[/bold]\n\n{movie.overview or 'No description available.'}\n\nRelease: {movie.release_date or 'Unknown'}  Rating: {movie.rating or '—'}\nGenres: {', '.join(movie.genres) or 'Unknown'}"))


@app.command("play")
def play_file(path: str = typer.Argument(..., metavar="PATH"), window: bool = typer.Option(True, "--window/--terminal")) -> None:
    """Play a local movie file with mpv."""
    file = Path(path).expanduser()
    if not file.is_file():
        console.print(f"[red]File not found:[/red] {file}")
        raise typer.Exit(1)
    video = Video(str(file), file.stem, "Local", url=str(file), metadata={"file_path": str(file)})
    try:
        code = play(video, str(file), window=window)
        MovieLibrary().record_playback(video)
        if code:
            console.print(f"mpv exited with code {code}")
    except FileNotFoundError:
        _mpv_help()


@app.command("library")
def library(scan: bool = typer.Option(False, "--scan", help="Scan ~/Movies and ~/Videos.")) -> None:
    """Show your local SQLite movie library."""
    personal = MovieLibrary()
    if scan:
        found = personal.scan(personal.default_folders())
        console.print(f"Scanned {len(found)} local video file(s).")
    rows = personal.database.list_movies()
    table = Table("Title", "Source", "Path")
    for row in rows:
        table.add_row(row["title"], row["provider"], row["file_path"] or row["url"] or "—")
    console.print(table if rows else "Library is empty. Use `broflixx library --scan` or play a local file.")


@app.command()
def history() -> None:
    """Show recent playback history from SQLite."""
    rows = MovieLibrary().database.history()
    table = Table("Title", "Source", "Position", "Watched")
    for row in rows:
        table.add_row(row["title"] or "Unknown", row["provider"] or "Unknown", f"{row['position']:.0f}s", row["watched_at"])
    console.print(table if rows else "No playback history yet.")


@app.command()
def watchlist() -> None:
    """Show the compatible legacy JSON watchlist."""
    _show_library("Watchlist", Library().watchlist())


@app.command()
def favorites() -> None:
    """Show movies marked favorite in the SQLite library."""
    rows = MovieLibrary().database.list_movies(favorites=True)
    table = Table("Title", "Source", "Path")
    for row in rows:
        table.add_row(row["title"], row["provider"], row["file_path"] or row["url"] or "—")
    console.print(table if rows else "No favorites yet.")


@app.command()
def doctor() -> None:
    """Check players, API configuration, and local Broflixx settings."""
    settings = load_settings()
    table = Table("Check", "Status", "Details")
    for player in detect_players():
        table.add_row(f"Player: {player.name}", "OK" if player.available else "missing", player.executable)
    table.add_row("TMDB API", "configured" if TMDBClient().configured else "missing", "TMDB_API_KEY")
    table.add_row("YouTube API", "configured" if __import__("os").getenv("YOUTUBE_API_KEY") else "missing", "YOUTUBE_API_KEY")
    table.add_row("Settings", "OK", str(settings))
    console.print(table)


@app.command("playlist")
def playlist(path: str) -> None:
    """List channels from a user-provided, authorized M3U playlist."""
    try:
        channels = parse_m3u(Path(path).expanduser())
    except OSError as exc:
        console.print(f"[red]Could not read playlist:[/red] {exc}")
        raise typer.Exit(1)
    table = Table("#", "Channel", "Group", "URL")
    for index, channel in enumerate(channels, 1):
        table.add_row(str(index), channel.name, channel.group, channel.url)
    console.print(table if channels else "No valid channels found.")


@app.command("download-source")
def download_source_command(source_id: str, output: str) -> None:
    """Download a cached authorized source with resume support."""
    source = ProviderManager().get_cached_source(source_id)
    if source is None:
        console.print("[red]Source ID is missing or expired.[/red] Run `moviecheck sources <query>` first.")
        raise typer.Exit(1)
    try:
        target = download_source(source, Path(output).expanduser())
    except (OSError, ValueError, requests.RequestException) as exc:
        console.print(f"[red]Download failed:[/red] {exc}")
        raise typer.Exit(1)
    console.print(f"Downloaded: {target}")


@app.command()
def favorite(path: str = typer.Argument(..., metavar="PATH")) -> None:
    """Mark a local movie file as a favorite."""
    file = Path(path).expanduser()
    if not file.is_file():
        console.print(f"[red]File not found:[/red] {file}")
        raise typer.Exit(1)
    video = Video(str(file), file.stem, "Local", url=str(file), metadata={"file_path": str(file)})
    MovieLibrary().add_video(video, file_path=str(file), favorite=True)
    console.print(f"Added to favorites: {file.stem}")


def _tmdb_call(callback):
    try:
        return list(callback(TMDBClient()))
    except MovieAPIError as exc:
        console.print(f"[yellow]{exc}[/yellow]")
        return []


def _show_movies(movies: list[Movie], title: str) -> None:
    if not movies:
        return
    table = Table("#", "Title", "Release", "Rating", "Language")
    for index, movie in enumerate(movies, 1):
        table.add_row(str(index), movie.title, movie.release_date[:4] or "—", f"{movie.rating:.1f}" if movie.rating is not None else "—", movie.language or "—")
    console.print(f"[bold]{title}[/bold]")
    console.print(table)
    if not any(source.playable for source in sources):
        console.print("[yellow]No MPV-playable source is available. Use `broflixx open-source SOURCE_ID` for an official external link.[/yellow]")


def _search_sources(query: str, *, window: bool) -> None:
    manager = ProviderManager()
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), transient=True) as progress:
        task = progress.add_task("Checking legal and authorized sources...", total=None)
        sources_found = manager.sources(query)
        progress.update(task, description="Source search complete")
    if not sources_found:
        console.print("No playable source found. Metadata may still be available above.")
        return
    playable = [source for source in sources_found if source.playable]
    if len(playable) == 1:
        source = playable[0]
        console.print(f"[green]One validated playable source found; starting {source.provider} automatically.[/green]")
        try:
            _play_and_record(source, window)
        except FileNotFoundError:
            _mpv_help()
        return
    _show_sources(sources_found, "Available provider sources")
    if not playable:
        return
    choice = typer.prompt(f"{NOTICE}\nSelect a playable number, or press Enter to exit", default="")
    if not choice:
        return
    try:
        source = sources_found[int(choice) - 1]
        if not source.playable:
            console.print(f"[yellow]That source is an external link, not an MPV stream.[/yellow] Use `broflixx open-source {source.source_id}`.")
            return
        if not source.playable:
            console.print(f"[yellow]That source is an external link, not an MPV stream.[/yellow] Use `broflixx open-source {source.source_id}`.")
            return
        _play_and_record(source, window)
    except (ValueError, IndexError, StopIteration):
        console.print("Invalid selection.")
    except FileNotFoundError:
        _mpv_help()


def _play_and_record(source: PlaybackSource, window: bool) -> None:
    play_source(source, window=window)
    video = Video(source.source_id, source.title, source.provider, url=source.url)
    Library().record(video)
    MovieLibrary().record_playback(video)


def _mpv_help() -> None:
    console.print("[red]mpv is not installed.[/red]")
    for platform, command in INSTALL.items():
        console.print(f"  {platform}: {command}")


def _show_sources(sources: list[PlaybackSource], title: str) -> None:
    if not sources:
        console.print("No validated sources found.")
        return
    table = Table("#", "Source ID", "Provider", "Type", "Quality", "Language", "Auth", "Status")
    for index, source in enumerate(sources, 1):
        table.add_row(str(index), source.source_id, source.provider, source.kind, source.quality, source.language or "—", "yes" if source.authorized else "unknown", "playable" if source.playable else "link/unavailable")
    console.print(f"[bold]{title}[/bold]")
    console.print(table)


def _show_provider_status(manager: ProviderManager) -> None:
    table = Table("ID", "Provider", "Version", "Enabled", "Status", "Content")
    for row in manager.statuses():
        table.add_row(str(row["id"]), str(row["name"]), str(row["version"]), "yes" if row["enabled"] else "no", str(row["status"]), str(row["content_types"]))
    console.print(table)


def _show_library(title: str, items: list[dict[str, object]]) -> None:
    console.print(f"[bold]{title}[/bold]")
    if not items:
        console.print("Nothing saved yet.")
        return
    table = Table("Title", "Provider", "ID")
    for item in items:
        table.add_row(str(item.get("title", "")), str(item.get("provider", "")), str(item.get("id", "")))
    console.print(table)
