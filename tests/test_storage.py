from broflixx.models import Video
from broflixx.storage import Library


def test_watchlist_and_history_json(tmp_path):
    library = Library(tmp_path)
    video = Video("abc", "A Film", "Fake")
    library.add_watchlist(video)
    library.add_watchlist(video)
    library.record(video)
    assert len(library.watchlist()) == 1
    assert len(library.history()) == 1
