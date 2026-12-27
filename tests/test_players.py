from unittest.mock import patch

from broflixx.players import choose_player, detect_players


def test_player_detection_and_preference():
    with patch("broflixx.players.shutil.which", side_effect=lambda name: "/usr/bin/" + name if name == "vlc" else None):
        players = detect_players()
        assert any(player.name == "VLC" and player.available for player in players)
        assert choose_player("VLC").name == "VLC"
        assert choose_player("mpv") is None
