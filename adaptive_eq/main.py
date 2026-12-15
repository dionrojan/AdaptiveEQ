"""CLI entry point for AdaptiveEQ (MVP listener)."""

from __future__ import annotations

from adaptive_eq.genre import resolve_genre
from adaptive_eq.player import TrackInfo, watch_tracks


def handle_track(track: TrackInfo) -> None:
    genre, source = resolve_genre(track)
    genre_label = f"{genre} ({source})" if genre else "unknown"
    print(f"[{track.player}] {track.status}: {track.display_name} | genre: {genre_label}")


def main() -> None:
    print("AdaptiveEQ listening for track changes via playerctl... (Ctrl+C to stop)")
    watch_tracks(handle_track)


if __name__ == "__main__":
    main()
