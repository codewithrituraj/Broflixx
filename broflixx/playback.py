import shutil
import subprocess
import webbrowser
from collections.abc import Sequence

from broflixx.models import Video
from broflixx.extension import PlaybackSource
from broflixx.sources import validate_source_url
from broflixx.players import choose_player


INSTALL = {
    "Windows": "winget install mpv",
    "macOS": "brew install mpv",
    "Linux": "sudo apt install mpv  (or use your distro's package manager)",
}


def play(video: Video, stream_url: str, window: bool = False) -> int:
    """Launch mpv with an argument list; user input never goes through a shell."""
    if not shutil.which("mpv"):
        raise FileNotFoundError("mpv")
    args: Sequence[str] = ["mpv", stream_url] if window else ["mpv", "--vo=tct", stream_url]
    return subprocess.run(args, check=False).returncode


def play_source(source: PlaybackSource, *, window: bool = True, subtitle: str | None = None) -> int:
    """Play a validated provider source without invoking a shell."""
    if not validate_source_url(source.url):
        raise ValueError("source URL is not allowed")
    if not source.playable:
        raise ValueError("provider has not marked this source playable")
    if not shutil.which("mpv"):
        raise FileNotFoundError("mpv")
    args = ["mpv"]
    if not window:
        args.append("--vo=tct")
    for subtitle_url in ([subtitle] if subtitle else source.subtitles):
        if validate_source_url(subtitle_url):
            args.extend(["--sub-file", subtitle_url])
    args.append(source.url)
    return subprocess.run(args, check=False).returncode


def play_source_with_player(source: PlaybackSource, *, player: str = "auto", window: bool = True,
                            subtitle: str | None = None) -> int:
    """Play a validated source with mpv, VLC, or IINA using safe arguments."""
    if not validate_source_url(source.url):
        raise ValueError("source URL is not allowed")
    if not source.playable:
        raise ValueError("provider has not marked this source playable")
    selected = choose_player(player)
    if selected is None:
        raise FileNotFoundError("No selected media player is installed")
    args = [selected.executable]
    if selected.name == "mpv":
        if not window:
            args.append("--vo=tct")
        for subtitle_url in ([subtitle] if subtitle else source.subtitles):
            if validate_source_url(subtitle_url):
                args.extend(["--sub-file", subtitle_url])
    elif selected.name == "VLC":
        args.append("--play-and-exit")
        if subtitle and validate_source_url(subtitle):
            args.extend([f"--sub-file={subtitle}"])
    elif selected.name == "IINA" and not window:
        args.append("--no-window")
    args.append(source.url)
    return subprocess.run(args, check=False).returncode


def open_source(source: PlaybackSource) -> bool:
    """Open an official/external source in the user's default browser."""
    if not validate_source_url(source.url) or not source.url.startswith(("http://", "https://")):
        raise ValueError("only HTTP(S) links can be opened externally")
    return bool(webbrowser.open(source.url))
