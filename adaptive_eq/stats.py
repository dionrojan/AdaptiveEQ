"""Terminal stats viewer for the AdaptiveEQ SQLite cache."""

from __future__ import annotations

import argparse
from pathlib import Path

from adaptive_eq.cache import DEFAULT_DB_PATH, TrackCache


def print_stats(db_path: Path = DEFAULT_DB_PATH, limit: int = 15) -> None:
    if not db_path.exists():
        print(f"No database found at {db_path}. Play some songs with AdaptiveEQ first.")
        return

    with TrackCache(db_path) as cache:
        unique_tracks, total_plays = cache.get_summary()
        if unique_tracks == 0:
            print("No tracks recorded yet. Play some songs with AdaptiveEQ first.")
            return

        print(f"=== AdaptiveEQ Stats ({db_path}) ===")
        print(f"Unique tracks: {unique_tracks} | Total plays: {total_plays}\n")

        print("Top Genres:")
        print(f"  {'Genre':<24} {'Tracks':>6} {'Plays':>6}")
        print(f"  {'-' * 24} {'-' * 6} {'-' * 6}")
        for genre, track_count, plays in cache.get_top_genres(limit):
            print(f"  {genre:<24} {track_count:>6} {plays:>6}")

        print(f"\nTop Tracks (up to {limit}):")
        print(f"  {'Plays':>5}  {'Genre':<18}  {'Track'}")
        print(f"  {'-' * 5}  {'-' * 18}  {'-' * 40}")
        for artist, title, genre, plays, _last_played in cache.get_top_tracks(limit):
            name = f"{artist} - {title}" if artist and title else (title or artist)
            print(f"  {plays:>5}  {genre:<18}  {name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="View cached AdaptiveEQ listening stats from SQLite."
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"Path to SQLite database (default: {DEFAULT_DB_PATH})",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=15,
        help="Maximum number of genres/tracks to display (default: 15)",
    )
    args = parser.parse_args()
    print_stats(db_path=args.db, limit=args.limit)


if __name__ == "__main__":
    main()
