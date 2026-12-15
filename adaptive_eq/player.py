"""Event-driven Now Playing listener powered by playerctl (MPRIS/D-Bus)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from typing import Callable, Optional

# Use ASCII unit separator to avoid breaking on "|" inside song titles/artists.
_SEP = "\x1f"
_FORMAT = _SEP.join(
    [
        "{{playerName}}",
        "{{status}}",
        "{{artist}}",
        "{{title}}",
        "{{album}}",
        "{{genre}}",
    ]
)


@dataclass(frozen=True)
class TrackInfo:
    player: str
    status: str
    artist: str
    title: str
    album: str = ""
    genre: str = ""

    @property
    def track_key(self) -> tuple[str, str]:
        return (self.artist.strip().lower(), self.title.strip().lower())

    @property
    def display_name(self) -> str:
        if self.artist and self.title:
            return f"{self.artist} - {self.title}"
        return self.title or self.artist or "(unknown track)"


def parse_line(line: str) -> Optional[TrackInfo]:
    parts = line.rstrip("\n").split(_SEP)
    if len(parts) != 6:
        return None
    player, status, artist, title, album, genre = (p.strip() for p in parts)
    if not title and not artist:
        return None
    return TrackInfo(
        player=player,
        status=status,
        artist=artist,
        title=title,
        album=album,
        genre=genre,
    )


def watch_tracks(
    on_track_change: Callable[[TrackInfo], None],
    player: Optional[str] = None,
) -> None:
    """Block and invoke on_track_change whenever the active track changes."""
    cmd = ["playerctl"]
    if player:
        cmd.extend(["--player", player])
    cmd.extend(["metadata", "--format", _FORMAT, "--follow"])

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    last_key: Optional[tuple[str, str]] = None
    try:
        assert process.stdout is not None
        for line in process.stdout:
            track = parse_line(line)
            if track is None:
                continue
            if track.track_key == last_key:
                continue
            last_key = track.track_key
            on_track_change(track)
    except KeyboardInterrupt:
        pass
    finally:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
