import shutil
import subprocess
from collections.abc import Sequence

from broflixx.models import Video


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
