"""SQLite cache for played tracks and their resolved genres."""

from __future__ import annotations

import json
import sqlite3
import threading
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
    override_profile TEXT,
    override_gains TEXT,
    PRIMARY KEY (artist_key, title_key)
)
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TrackCache:
    """Stores resolved track genres, play history, and per-song EQ overrides in SQLite."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.execute(_CREATE_TABLE_SQL)
        self._migrate_columns()
        self._conn.commit()

    def _migrate_columns(self) -> None:
        cols = {
            row[1]
            for row in self._conn.execute("PRAGMA table_info(tracks)").fetchall()
        }
        if "override_profile" not in cols:
            self._conn.execute("ALTER TABLE tracks ADD COLUMN override_profile TEXT")
        if "override_gains" not in cols:
            self._conn.execute("ALTER TABLE tracks ADD COLUMN override_gains TEXT")

    def get(self, track: TrackInfo) -> Optional[tuple[str, str]]:
        """Return (genre, source) for a cached track, or None if not found."""
        artist_key, title_key = track.track_key
        with self._lock:
            row = self._conn.execute(
                "SELECT genre, source FROM tracks WHERE artist_key = ? AND title_key = ?",
                (artist_key, title_key),
            ).fetchone()
        if row is None:
            return None
        return (row[0], row[1])

    def get_override(
        self, track: TrackInfo
    ) -> Optional[tuple[Optional[str], Optional[list[float]]]]:
        """Return (override_profile, override_gains) for a track, or None."""
        artist_key, title_key = track.track_key
        with self._lock:
            row = self._conn.execute(
                """
                SELECT override_profile, override_gains
                FROM tracks
                WHERE artist_key = ? AND title_key = ?
                """,
                (artist_key, title_key),
            ).fetchone()
        if row is None:
            return None
        profile, gains_json = row
        if not profile and not gains_json:
            return None
        gains = json.loads(gains_json) if gains_json else None
        return (profile, gains)

    def set_override(
        self,
        track: TrackInfo,
        profile: Optional[str] = None,
        gains: Optional[list[float]] = None,
        genre: str = "Unknown",
    ) -> None:
        """Save a per-song EQ override (preset name and/or custom 10-band gains)."""
        artist_key, title_key = track.track_key
        gains_json = json.dumps([round(float(g), 2) for g in gains]) if gains is not None else None
        now = _utc_now()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO tracks (
                    artist_key, title_key, artist, title, genre, source,
                    play_count, last_played_at, override_profile, override_gains
                ) VALUES (?, ?, ?, ?, ?, 'manual', 1, ?, ?, ?)
                ON CONFLICT(artist_key, title_key) DO UPDATE SET
                    override_profile = excluded.override_profile,
                    override_gains = excluded.override_gains
                """,
                (artist_key, title_key, track.artist, track.title, genre, now, profile, gains_json),
            )
            self._conn.commit()

    def clear_override(self, track: TrackInfo) -> None:
        """Remove any saved per-song EQ override for a track."""
        artist_key, title_key = track.track_key
        with self._lock:
            self._conn.execute(
                """
                UPDATE tracks
                SET override_profile = NULL, override_gains = NULL
                WHERE artist_key = ? AND title_key = ?
                """,
                (artist_key, title_key),
            )
            self._conn.commit()

    def record_play(self, track: TrackInfo, genre: str, source: str) -> None:
        """Insert a track or increment its play count if it already exists."""
        artist_key, title_key = track.track_key
        now = _utc_now()
        with self._lock:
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
        with self._lock:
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
        with self._lock:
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
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*), COALESCE(SUM(play_count), 0) FROM tracks"
            ).fetchone()
        return (int(row[0]), int(row[1]))

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def __enter__(self) -> TrackCache:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
