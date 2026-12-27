from unittest.mock import Mock

import requests

from broflixx.models import Video
from broflixx.providers.archive import InternetArchiveExtension, InternetArchiveProvider


def response(payload):
    result = Mock()
    result.json.return_value = payload
    result.raise_for_status.return_value = None
    return result


def test_archive_search_and_mp4_preference():
    session = Mock()
    session.get.side_effect = [response({"response": {"docs": [{"identifier": "film", "title": "Film", "year": "1940"}]}}), response({"files": [{"name": "film.mpeg4", "format": "MPEG4"}, {"name": "film_512kb.mp4", "format": "VBR MP4"}]})]
    provider = InternetArchiveProvider(session=session)
    video = provider.search("film")[0]
    assert video.year == 1940
    assert provider.get_stream(video).endswith("film.mpeg4")
    assert session.get.call_args_list[0].kwargs["timeout"] == 10.0


def test_archive_handles_timeout_and_missing_files():
    session = Mock()
    session.get.side_effect = requests.Timeout()
    provider = InternetArchiveProvider(session=session)
    assert provider.search("film") == []
    assert provider.get_stream(Video("x", "x", provider.name)) is None


def test_archive_handles_no_mp4():
    session = Mock()
    session.get.return_value = response({"files": [{"name": "readme.txt", "format": "Text"}]})
    assert InternetArchiveProvider(session=session).get_stream(Video("x", "x", "Internet Archive")) is None


def test_archive_extension_parses_metadata_subtitles_and_accessibility():
    session = Mock()
    metadata = {"metadata": {"title": "Film", "year": "1940", "language": "en", "license": "Public Domain"}, "files": [
        {"name": "film_512kb.mp4", "format": "VBR MP4", "size": "100"},
        {"name": "film_720.mp4", "format": "MPEG4", "height": 720, "size": "1000"},
        {"name": "film.en.vtt", "format": "WebVTT"},
    ]}
    search_response = response({"response": {"docs": [{"identifier": "film", "title": "Film", "year": "1940"}]}})
    get_response = response(metadata)
    head_response = Mock(status_code=206)
    session.get.side_effect = [search_response, get_response]
    session.head.return_value = head_response
    extension = InternetArchiveExtension(session=session)
    movie = extension.details(extension.search("film")[0])
    source = extension.sources(movie)[0]
    assert source.url.endswith("film_720.mp4")
    assert source.quality == "720p"
    assert source.subtitles[0].endswith("film.en.vtt")
    assert source.playable is True
    assert session.head.call_count == 2


def test_archive_legal_search_filters_unlicensed_items():
    session = Mock()
    search_response = response({"response": {"docs": [
        {"identifier": "open", "title": "Open Film", "year": "1940"},
        {"identifier": "unknown", "title": "Unknown Film", "year": "1941"},
    ]}})
    session.get.side_effect = [
        search_response,
        response({"metadata": {"title": "Open Film", "license": "Creative Commons Attribution"}, "files": []}),
        response({"metadata": {"title": "Unknown Film"}, "files": []}),
    ]
    results = InternetArchiveExtension(session=session).search_legal("film")
    assert [movie.title for movie in results] == ["Open Film"]
