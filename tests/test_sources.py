from broflixx.sources import classify_source


def test_source_labels():
    assert classify_source("Internet Archive", "https://archive.org/x").kind == "public_domain"
    assert classify_source("Local", "/Movies/a.mkv", local=True).verified is True
    assert classify_source("Unknown", "https://example.test").kind == "unverified"
