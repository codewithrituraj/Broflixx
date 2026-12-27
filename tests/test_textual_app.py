import pytest


pytest.importorskip("textual")

from broflixx.extension import ProviderMovie  # noqa: E402
from broflixx.textual_app import BroflixxApp, SearchItem  # noqa: E402


def test_textual_app_contract():
    app = BroflixxApp()
    assert app.TITLE.startswith("Broflixx")
    item = SearchItem("Film", "Internet Archive", ProviderMovie("1", "Film", "Internet Archive"), True)
    assert item.archive is True
