from broflixx.config import Settings, load_settings, save_settings


def test_settings_round_trip(tmp_path):
    path = tmp_path / "settings.json"
    save_settings(Settings(player="VLC", resolution="1080p"), path)
    loaded = load_settings(path)
    assert loaded.player == "VLC"
    assert loaded.resolution == "1080p"
