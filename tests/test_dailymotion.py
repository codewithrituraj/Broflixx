from unittest.mock import Mock

from broflixx.providers.dailymotion import DailymotionExtension


def test_dailymotion_search_and_availability():
    session = Mock()
    search_response = Mock()
    search_response.raise_for_status.return_value = None
    search_response.json.return_value = {"list": [{"id": "x1", "title": "Film", "url": "https://www.dailymotion.com/video/x1", "language": "en"}]}
    head_response = Mock(status_code=200)
    session.get.return_value = search_response
    session.head.return_value = head_response
    extension = DailymotionExtension(api_key="public-key", session=session)
    movie = extension.search("film")[0]
    source = extension.sources(movie)[0]
    assert movie.external_ids["dailymotion"] == "x1"
    assert source.url.endswith("/x1")
    assert source.metadata["available"] is True
    assert source.playable is False
    assert session.get.call_args.kwargs["params"]["search"] == "film"
    assert session.get.call_args.kwargs["params"]["fields"] == "id,title,url,language,thumbnail,duration"
    assert session.get.call_args.kwargs["params"]["key"] == "public-key"
