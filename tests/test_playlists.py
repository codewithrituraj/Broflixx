from broflixx.playlists import parse_m3u


def test_parse_authorized_local_m3u(tmp_path):
    path = tmp_path / "channels.m3u"
    path.write_text('#EXTM3U\n#EXTINF:-1 group-title="News",Example News\nhttps://example.test/news.m3u8\n', encoding="utf-8")
    channels = parse_m3u(path)
    assert channels[0].name == "Example News"
    assert channels[0].group == "News"
