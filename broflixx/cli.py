import logging
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from broflixx.library import MovieLibrary
from broflixx.models import Movie, Video
from broflixx.movie_api import MovieAPIError, TMDBClient
from broflixx.playback import INSTALL, play
from broflixx.providers.discovery import load_providers
from broflixx.storage import Library

app = typer.Typer(add_completion=False, help="Universal legal movie discovery and terminal playback.")
console = Console()
NOTICE = "Use only official or legal sources. Do not scrape piracy sites or bypass DRM."


@app.callback(invoke_without_command=True)
def main(ctx: typer.Context) -> None:
    logging.basicConfig(level=logging.WARNING)
    if ctx.invoked_subcommand is None:
        console.print(Panel.fit("[bold cyan]Broflixx[/bold cyan]\nUniversal Movie Discovery & Terminal Playback\n\n" + NOTICE))
        console.print("[bold]Commands[/bold]")
        console.print("  search, trending, popular, browse, info, play, library, history, watchlist, favorites")
        if not TMDBClient().configured:
            console.print("[yellow]Tip:[/yellow] set TMDB_API_KEY for broad movie metadata discovery.")


@app.command()
def search(query: str, page: int = typer.Option(1, min=1), window: bool = typer.Option(False, "--window")) -> None:
    """Search movie metadata and legal/authorized playable sources."""
    movies = _tmdb_call(lambda api: api.search(query, page=page))
    _show_movies(movies, f"Search: {query}")
    _search_sources(query, window=window)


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


def _search_sources(query: str, *, window: bool) -> None:
    providers = load_providers()
    videos: list[Video] = []
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), transient=True) as progress:
        task = progress.add_task("Checking legal and authorized sources...", total=None)
        for provider in providers:
            try:
                videos.extend(provider.search(query))
            except Exception as exc:
                logging.warning("Provider %s failed: %s", provider.name, exc)
        progress.update(task, description="Source search complete")
    if not videos:
        console.print("No playable source found. Metadata may still be available above.")
        return
    table = Table("#", "Title", "Provider", "Year")
    for index, video in enumerate(videos, 1):
        table.add_row(str(index), video.title, video.provider, str(video.year or "—"))
    console.print(table)
    choice = typer.prompt(f"{NOTICE}\nSelect a playable number, or press Enter to exit", default="")
    if not choice:
        return
    try:
        video = videos[int(choice) - 1]
        provider = next(p for p in providers if p.name == video.provider)
        stream = provider.get_stream(video)
        if not stream:
            console.print("This source has no playable stream file.")
            return
        play(video, stream, window)
        Library().record(video)
        MovieLibrary().record_playback(video)
    except (ValueError, IndexError, StopIteration):
        console.print("Invalid selection.")
    except FileNotFoundError:
        _mpv_help()


def _mpv_help() -> None:
    console.print("[red]mpv is not installed.[/red]")
    for platform, command in INSTALL.items():
        console.print(f"  {platform}: {command}")


def _show_library(title: str, items: list[dict[str, object]]) -> None:
    console.print(f"[bold]{title}[/bold]")
    if not items:
        console.print("Nothing saved yet.")
        return
    table = Table("Title", "Provider", "ID")
    for item in items:
        table.add_row(str(item.get("title", "")), str(item.get("provider", "")), str(item.get("id", "")))
    console.print(table)
