from pathlib import Path

from broflixx.models import Video
from broflixx.providers.base import Provider
from broflixx.providers.discovery import load_providers


def test_loads_fake_provider_and_skips_broken(tmp_path: Path):
    (tmp_path / "fake.py").write_text("""from broflixx.models import Video\nfrom broflixx.providers.base import Provider\nclass FakeProvider(Provider):\n name='Fake'\n def search(self, query): return [Video('1', query, self.name)]\n def get_stream(self, video): return 'https://example.test/video.mp4'\n""")
    (tmp_path / "broken.py").write_text("raise RuntimeError('bad import')")
    providers = load_providers(tmp_path)
    assert len(providers) == 1
    assert providers[0].search("hello")[0].title == "hello"
