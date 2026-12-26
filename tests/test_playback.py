from unittest.mock import patch

from broflixx.models import Video
from broflixx.extension import PlaybackSource
from broflixx.playback import open_source, play, play_source


def test_playback_uses_argument_list_and_terminal_video():
    with patch("broflixx.playback.shutil.which", return_value="/usr/bin/mpv"), patch("broflixx.playback.subprocess.run") as run:
        run.return_value.returncode = 0
        play(Video("1", "title", "Fake"), "https://example.test/a?x=1", window=False)
        assert run.call_args.args[0] == ["mpv", "--vo=tct", "https://example.test/a?x=1"]
        assert run.call_args.kwargs["check"] is False


def test_play_source_rejects_unsafe_url():
    with patch("broflixx.playback.shutil.which", return_value="/usr/bin/mpv"):
        try:
            play_source(PlaybackSource("x", "Fake", "title", "javascript:alert(1)", playable=True))
        except ValueError as exc:
            assert "URL" in str(exc)
        else:
            raise AssertionError("unsafe URL was accepted")


def test_play_source_adds_subtitle_without_shell():
    with patch("broflixx.playback.shutil.which", return_value="/usr/bin/mpv"), patch("broflixx.playback.subprocess.run") as run:
        run.return_value.returncode = 0
        play_source(PlaybackSource("x", "Fake", "title", "https://example.test/movie.mp4", subtitles=["https://example.test/sub.vtt"], playable=True))
        assert run.call_args.args[0] == ["mpv", "--sub-file", "https://example.test/sub.vtt", "https://example.test/movie.mp4"]


def test_open_source_uses_default_browser_for_external_link():
    source = PlaybackSource("x", "YouTube", "title", "https://www.youtube.com/watch?v=abc", playable=False)
    with patch("broflixx.playback.webbrowser.open", return_value=True) as opened:
        assert open_source(source) is True
        opened.assert_called_once_with(source.url)
