from broflixx.database import Database


def test_sqlite_library_and_resume(tmp_path):
    db = Database(tmp_path / "library.sqlite3")
    db.upsert({"key": "Local:1", "title": "Film", "provider": "Local", "video_id": "1", "file_path": "/tmp/film.mkv"})
    db.add_history("Local:1", 123.5)
    assert db.list_movies()[0]["title"] == "Film"
    assert db.resume_position("Local:1") == 123.5
    assert db.history()[0]["provider"] == "Local"
    db.close()
