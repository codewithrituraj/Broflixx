import json
import sys

from broflixx.cloudstream_bridge import CloudStreamBridgeExtension
from broflixx.provider_manager import ProviderManager


def _bridge_script(tmp_path):
    script = tmp_path / "bridge.py"
    script.write_text("""import json, sys
for line in sys.stdin:
    request = json.loads(line)
    if request['op'] == 'health':
        response = {'ready': True, 'message': 'fake approved adapter'}
    elif request['op'] == 'search':
        response = {'results': [{'id': '1', 'title': 'Legal Film', 'provider': 'Approved', 'year': 2020}]}
    elif request['op'] == 'sources':
        response = {'sources': [
            {'source_id': 'approved:1', 'url': 'https://example.test/movie.m3u8', 'kind': 'authorized_third_party', 'authorized': True, 'playable': True, 'quality': '720p'},
            {'source_id': 'bad:1', 'url': 'https://example.test/bad.m3u8', 'kind': 'unverified', 'authorized': False, 'playable': True}
        ]}
    else:
        response = {'movie': {'id': '1', 'title': 'Legal Film', 'provider': 'Approved'}}
    print(json.dumps(response), flush=True)
""", encoding="utf-8")
    return [sys.executable, str(script)]


def test_bridge_json_lines_and_source_policy(tmp_path):
    extension = CloudStreamBridgeExtension(command=_bridge_script(tmp_path))
    ok, message = extension.healthcheck()
    assert ok is True
    assert message == "fake approved adapter"
    movie = extension.search("film")[0]
    sources = extension.sources(movie)
    assert len(sources) == 1
    assert sources[0].source_id == "approved:1"
    assert sources[0].playable is True
    extension.close()


def test_cloudstream_bridge_is_disabled_by_default(tmp_path):
    manager = ProviderManager(settings_path=tmp_path / "providers.json")
    status = next(row for row in manager.statuses() if row["id"] == "cloudstream-jvm-bridge")
    assert status["enabled"] is False
