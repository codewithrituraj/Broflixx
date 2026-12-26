from unittest.mock import patch

from broflixx.models import Video
from broflixx.playback import play


def test_playback_uses_argument_list_and_terminal_video():
    with patch("broflixx.playback.shutil.which", return_value="/usr/bin/mpv"), patch("broflixx.playback.subprocess.run") as run:
        run.return_value.returncode = 0
        play(Video("1", "title", "Fake"), "https://example.test/a?x=1", window=False)
        assert run.call_args.args[0] == ["mpv", "--vo=tct", "https://example.test/a?x=1"]
        assert run.call_args.kwargs["check"] is False
