"""SQLite cache for played tracks and their resolved genres."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from adaptive_eq.player import TrackInfo

DEFAULT_DB_PATH = Path("adaptive_eq.db")

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS tracks (
    artist_key TEXT NOT NULL,
    title_key TEXT NOT NULL,
    artist TEXT NOT NULL,
    title TEXT NOT NULL,
    genre TEXT NOT NULL,
    source TEXT NOT NULL,
    play_count INTEGER NOT NULL DEFAULT 1,
    last_played_at TEXT NOT NULL,
    PRIMARY KEY (artist_key, title_key)
)
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TrackCache:
    """Stores resolved track genres and play history in a local SQLite database."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute(_CREATE_TABLE_SQL)
        self._conn.commit()

    def get(self, track: TrackInfo) -> Optional[tuple[str, str]]:
        """Return (genre, source) for a cached track, or None if not found."""
        artist_key, title_key = track.track_key
        row = self._conn.execute(
            "SELECT genre, source FROM tracks WHERE artist_key = ? AND title_key = ?",
            (artist_key, title_key),
        ).fetchone()
        if row is None:
            return None
        return (row[0], row[1])

    def record_play(self, track: TrackInfo, genre: str, source: str) -> None:
        """Insert a track or increment its play count if it already exists."""
        artist_key, title_key = track.track_key
        now = _utc_now()
        self._conn.execute(
            """
            INSERT INTO tracks (
                artist_key, title_key, artist, title, genre, source, play_count, last_played_at
            ) VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            ON CONFLICT(artist_key, title_key) DO UPDATE SET
                artist = excluded.artist,
                title = excluded.title,
                genre = excluded.genre,
                source = excluded.source,
                play_count = play_count + 1,
                last_played_at = excluded.last_played_at
            """,
            (artist_key, title_key, track.artist, track.title, genre, source, now),
        )
        self._conn.commit()

    def get_top_tracks(
        self, limit: int = 20
    ) -> list[tuple[str, str, str, int, str]]:
        """Return (artist, title, genre, play_count, last_played_at) ordered by plays."""
        return self._conn.execute(
            """
            SELECT artist, title, genre, play_count, last_played_at
            FROM tracks
            ORDER BY play_count DESC, last_played_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    def get_top_genres(self, limit: int = 10) -> list[tuple[str, int, int]]:
        """Return (genre, track_count, total_plays) ordered by total plays."""
        return self._conn.execute(
            """
            SELECT genre, COUNT(*) AS track_count, SUM(play_count) AS total_plays
            FROM tracks
            GROUP BY genre
            ORDER BY total_plays DESC, track_count DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    def get_summary(self) -> tuple[int, int]:
        """Return (unique_tracks, total_plays)."""
        row = self._conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(play_count), 0) FROM tracks"
        ).fetchone()
        return (int(row[0]), int(row[1]))

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> TrackCache:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
