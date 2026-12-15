"""CLI entry point for AdaptiveEQ (MVP listener)."""

from __future__ import annotations

from adaptive_eq.cache import TrackCache
from adaptive_eq.genre import resolve_genre
from adaptive_eq.player import TrackInfo, watch_tracks


def handle_track(track: TrackInfo, cache: TrackCache) -> None:
    genre, source = resolve_genre(track, cache=cache)
    genre_label = f"{genre} ({source})" if genre else "unknown"
    print(f"[{track.player}] {track.status}: {track.display_name} | genre: {genre_label}")


def main() -> None:
    print("AdaptiveEQ listening for track changes via playerctl... (Ctrl+C to stop)")
    with TrackCache() as cache:
        watch_tracks(lambda track: handle_track(track, cache))


if __name__ == "__main__":
    main()
