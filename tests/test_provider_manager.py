from pathlib import Path

from broflixx.extension import PlaybackSource, ProviderExtension, ProviderMovie
from broflixx.provider_manager import ProviderManager, slug


class FakeExtension(ProviderExtension):
    name = "Fake Provider"
    version = "2.0"
    content_types = ("movie",)

    def search(self, query):
        return [ProviderMovie("1", "Interstellar", self.name, year=2014)]

    def sources(self, movie):
        return [PlaybackSource("fake:1", self.name, movie.title, "https://example.test/movie.mp4", quality="720p", playable=True)]


class DuplicateExtension(FakeExtension):
    name = "Second Provider"


class BrokenExtension(ProviderExtension):
    name = "Broken Provider"

    def search(self, query):
        raise RuntimeError("offline")

    def sources(self, movie):
        return []


def manager_with(*extensions, tmp_path: Path):
    manager = ProviderManager(settings_path=tmp_path / "providers.json")
    manager.extensions = {slug(ext.name): ext for ext in extensions}
    return manager


def test_provider_registration_and_enable_disable(tmp_path):
    manager = manager_with(FakeExtension(), tmp_path=tmp_path)
    assert manager.statuses()[0]["enabled"] is True
    assert manager.set_enabled("fake-provider", False) is True
    assert manager.search("x") == []
    assert manager.set_enabled("fake-provider", True) is True


def test_multiple_providers_are_deduplicated_and_failed_isolated(tmp_path):
    manager = manager_with(FakeExtension(), DuplicateExtension(), BrokenExtension(), tmp_path=tmp_path)
    results = manager.search("interstellar")
    assert len(results) == 1
    assert "broken-provider" in manager.errors


def test_duplicate_movie_keeps_sources_from_each_provider(tmp_path):
    manager = manager_with(FakeExtension(), DuplicateExtension(), tmp_path=tmp_path)
    found = manager.sources("interstellar")
    assert {source.provider for source in found} == {"Fake Provider", "Second Provider"}


def test_sources_are_cached_and_reloaded(tmp_path):
    manager = manager_with(FakeExtension(), tmp_path=tmp_path)
    found = manager.sources("interstellar")
    assert found[0].quality == "720p"
    reloaded = ProviderManager(settings_path=tmp_path / "providers.json")
    assert reloaded.get_cached_source("fake:1").url == "https://example.test/movie.mp4"


def test_provider_diagnostics_reports_response_time(tmp_path):
    manager = manager_with(FakeExtension(), tmp_path=tmp_path)
    rows = manager.test()
    assert rows[0]["ok"] is True
    assert rows[0]["milliseconds"] >= 0
