import sqlite3
from pathlib import Path
from typing import Any


class Database:
    """Small SQLite persistence layer for personal, local-only data."""

    def __init__(self, path: Path):
        self.path = path
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.connection = sqlite3.connect(self.path)
        except (OSError, sqlite3.OperationalError):
            self.path = Path.cwd() / ".broflixx" / "library.sqlite3"
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS movies (
                key TEXT PRIMARY KEY, title TEXT NOT NULL, provider TEXT NOT NULL,
                video_id TEXT NOT NULL, url TEXT, year INTEGER, description TEXT,
                file_path TEXT, favorite INTEGER NOT NULL DEFAULT 0, added_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, movie_key TEXT NOT NULL,
                position REAL NOT NULL DEFAULT 0, watched_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        self.connection.commit()

    def upsert(self, data: dict[str, Any], *, favorite: bool | None = None) -> None:
        key = str(data["key"])
        current = self.connection.execute("SELECT favorite FROM movies WHERE key = ?", (key,)).fetchone()
        value = int(favorite if favorite is not None else (current[0] if current else False))
        self.connection.execute("""INSERT INTO movies(key,title,provider,video_id,url,year,description,file_path,favorite)
            VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET title=excluded.title, url=excluded.url,
            description=excluded.description, year=excluded.year, file_path=excluded.file_path, favorite=excluded.favorite""",
            (key, data.get("title", "Untitled"), data.get("provider", "Local"), data.get("video_id", key), data.get("url"), data.get("year"), data.get("description", ""), data.get("file_path"), value))
        self.connection.commit()

    def add_history(self, key: str, position: float = 0) -> None:
        self.connection.execute("INSERT INTO history(movie_key, position) VALUES(?, ?)", (key, position))
        self.connection.commit()

    def list_movies(self, *, favorites: bool = False) -> list[sqlite3.Row]:
        query = "SELECT * FROM movies WHERE favorite = 1 ORDER BY added_at DESC" if favorites else "SELECT * FROM movies ORDER BY added_at DESC"
        return list(self.connection.execute(query))

    def history(self) -> list[sqlite3.Row]:
        return list(self.connection.execute("SELECT h.*, m.title, m.provider FROM history h LEFT JOIN movies m ON m.key=h.movie_key ORDER BY h.watched_at DESC"))

    def resume_position(self, key: str) -> float:
        row = self.connection.execute("SELECT position FROM history WHERE movie_key=? ORDER BY watched_at DESC LIMIT 1", (key,)).fetchone()
        return float(row[0]) if row else 0.0

    def close(self) -> None:
        self.connection.close()
