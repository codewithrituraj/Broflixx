from unittest.mock import Mock

from broflixx.providers.youtube import YouTubeExtension


def test_youtube_data_api_search_and_link_source():
    session = Mock()
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"items": [{"id": {"videoId": "abc123"}, "snippet": {"title": "Official Film", "description": "Trailer", "channelId": "channel1", "channelTitle": "Studio", "defaultAudioLanguage": "en"}}]}
    session.get.return_value = response
    extension = YouTubeExtension(api_key="secret", session=session)
    movie = extension.search("film")[0]
    source = extension.sources(movie)[0]
    assert movie.external_ids["youtube"] == "abc123"
    assert source.url == "https://www.youtube.com/watch?v=abc123"
    assert source.playable is False
    assert source.kind == "official_link"
    assert session.get.call_args.kwargs["params"]["key"] == "secret"


def test_youtube_without_key_is_not_ready():
    ok, message = YouTubeExtension(api_key=None).healthcheck()
    assert ok is False
    assert "YOUTUBE_API_KEY" in message
