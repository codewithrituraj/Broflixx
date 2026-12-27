from unittest.mock import Mock

from broflixx.movie_api import TMDBClient


def test_tmdb_search_maps_metadata():
    session = Mock()
    response = Mock()
    response.json.return_value = {"results": [{"id": 42, "title": "Inception", "overview": "Dreams", "release_date": "2010-07-16", "vote_average": 8.8, "original_language": "en", "poster_path": "/poster.jpg"}]}
    response.raise_for_status.return_value = None
    session.get.return_value = response
    movies = TMDBClient(api_key="test", session=session).search("incep")
    assert movies[0].title == "Inception"
    assert movies[0].rating == 8.8
    assert movies[0].poster_path.endswith("/poster.jpg")


def test_tmdb_requires_key():
    from broflixx.movie_api import MovieAPIError
    try:
        TMDBClient(api_key=None).search("x")
    except MovieAPIError as exc:
        assert "TMDB_API_KEY" in str(exc)
    else:
        raise AssertionError("missing API key should be reported")


def test_tmdb_india_watch_options_uses_provider_groups():
    session = Mock()
    response = Mock()
    response.json.return_value = {"results": {"IN": {
        "link": "https://www.justwatch.com/in/movie/example",
        "flatrate": [{"provider_name": "ExampleStream"}],
        "rent": [{"provider_name": "ExampleRent"}],
    }}}
    response.raise_for_status.return_value = None
    session.get.return_value = response
    options = TMDBClient(api_key="test", session=session).india_watch_options("42")
    assert {item["name"] for item in options} == {"ExampleStream", "ExampleRent"}
    assert {item["type"] for item in options} == {"flatrate", "rent"}
