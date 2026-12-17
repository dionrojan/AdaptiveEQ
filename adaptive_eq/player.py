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

    last_state: Optional[tuple[tuple[str, str], str]] = None
    try:
        assert process.stdout is not None
        for line in process.stdout:
            track = parse_line(line)
            if track is None:
                continue
            state_key = (track.track_key, track.status)
            if state_key == last_state:
                continue
            last_state = state_key
            on_track_change(track)
    except KeyboardInterrupt:
        pass
    finally:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()


def get_playback_progress(player: Optional[str] = None) -> tuple[float, float, str]:
    """Return (position_sec, duration_sec, status) from playerctl, or (0.0, 0.0, 'Idle')."""
    base = ["playerctl"]
    if player:
        base.extend(["--player", player])

    try:
        res = subprocess.run(
            [*base, "metadata", "--format", "{{status}}\x1f{{position}}\x1f{{mpris:length}}"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return (0.0, 0.0, "Idle")

    if res.returncode != 0 or not res.stdout.strip():
        return (0.0, 0.0, "Idle")

    parts = res.stdout.strip().split("\x1f")
    if len(parts) != 3:
        return (0.0, 0.0, "Idle")

    status, pos_raw, len_raw = (p.strip() for p in parts)
    try:
        # playerctl {{position}} is in microseconds (just like mpris:length)
        pos_sec = float(pos_raw) / 1_000_000.0 if pos_raw else 0.0
    except ValueError:
        pos_sec = 0.0
    try:
        dur_sec = float(len_raw) / 1_000_000.0 if len_raw else 0.0
    except ValueError:
        dur_sec = 0.0
    return (max(0.0, pos_sec), max(0.0, dur_sec), status or "Idle")


def send_player_command(action: str, player: Optional[str] = None) -> bool:
    """Run a playerctl transport command ('play-pause', 'next', 'previous', '10+', '10-')."""
    base = ["playerctl"]
    if player:
        base.extend(["--player", player])

    if action in ("play-pause", "next", "previous"):
        cmd = [*base, action]
    elif action in ("10+", "10-"):
        cmd = [*base, "position", action]
    else:
        return False

    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, check=False)
        return res.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def seek_to_position(seconds: float, player: Optional[str] = None) -> bool:
    """Seek the active player to an absolute position in seconds."""
    cmd = ["playerctl"]
    if player:
        cmd.extend(["--player", player])
    cmd.extend(["position", f"{max(0.0, seconds):.2f}"])
    try:
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=2, check=False)
        return res.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False
