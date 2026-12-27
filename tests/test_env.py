from broflixx.env import _load_file


def test_env_file_does_not_override_existing_variables(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("BROFLIXX_TEST_KEY=file-value\nBROFLIXX_OTHER='quoted'\n", encoding="utf-8")
    monkeypatch.setenv("BROFLIXX_TEST_KEY", "shell-value")
    _load_file(path)
    assert __import__("os").environ["BROFLIXX_TEST_KEY"] == "shell-value"
    assert __import__("os").environ["BROFLIXX_OTHER"] == "quoted"
