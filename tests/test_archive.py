from unittest.mock import Mock

import requests

from broflixx.models import Video
from broflixx.providers.archive import InternetArchiveProvider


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
