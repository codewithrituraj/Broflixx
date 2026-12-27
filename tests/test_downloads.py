from unittest.mock import Mock

from broflixx.downloads import download_source
from broflixx.extension import PlaybackSource


def test_download_resumes_partial_authorized_source(tmp_path):
    target = tmp_path / "film.mp4"
    partial = tmp_path / "film.mp4.part"
    partial.write_bytes(b"old-")
    response = Mock(status_code=206)
    response.iter_content.return_value = [b"new"]
    response.raise_for_status.return_value = None
    session = Mock()
    session.get.return_value = response
    source = PlaybackSource("x", "Internet Archive", "Film", "https://archive.org/film.mp4",
                            kind="public_domain", authorized=True, playable=True)
    download_source(source, target, session=session)
    assert target.read_bytes() == b"old-new"
    assert session.get.call_args.kwargs["headers"] == {"Range": "bytes=4-"}
