"""Event-driven Now Playing listener powered by playerctl (MPRIS/D-Bus)."""

from __future__ import annotations

import subprocess
import threading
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


def list_players() -> list[str]:
    """Return unique active MPRIS player names (e.g. ['firefox', 'kdeconnect'])."""
    try:
        res = subprocess.run(
            ["playerctl", "-l"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if res.returncode != 0 or not res.stdout.strip():
        return []

    seen: list[str] = []
    for line in res.stdout.splitlines():
        name = line.strip().split(".")[0]
        if name and name not in seen:
            seen.append(name)
    return seen


def get_current_track(player: Optional[str] = None) -> Optional[TrackInfo]:
    """Fetch the current TrackInfo once for the active or specified player."""
    cmd = ["playerctl"]
    if player and player != "auto":
        cmd.extend(["--player", player])
    cmd.extend(["metadata", "--format", _FORMAT])
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=1.5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if res.returncode != 0 or not res.stdout.strip():
        return None
    return parse_line(res.stdout.splitlines()[0])


def watch_tracks(
    on_track_change: Callable[[TrackInfo], None],
    player: Optional[str] = None,
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Block and invoke on_track_change whenever the active track changes."""
    cmd = ["playerctl"]
    if player and player != "auto":
        cmd.extend(["--player", player])
    cmd.extend(["metadata", "--format", _FORMAT, "--follow"])

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    if stop_event is not None:
        def _watch_stop() -> None:
            stop_event.wait()
            if process.poll() is None:
                process.terminate()

        threading.Thread(target=_watch_stop, daemon=True).start()

    last_state: Optional[tuple[tuple[str, str], str]] = None
    try:
        assert process.stdout is not None
        for line in process.stdout:
            if stop_event is not None and stop_event.is_set():
                break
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
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()


def get_playback_progress(player: Optional[str] = None) -> tuple[float, float, str]:
    """Return (position_sec, duration_sec, status) from playerctl, or (0.0, 0.0, 'Idle')."""
    base = ["playerctl"]
    if player and player != "auto":
        base.extend(["--player", player])

    status = "Idle"
    dur_sec = 0.0
    pos_sec: Optional[float] = None

    try:
        meta = subprocess.run(
            [*base, "metadata", "--format", "{{status}}\x1f{{mpris:length}}\x1f{{position}}"],
            capture_output=True,
            text=True,
            timeout=2.5,
            check=False,
        )
        if meta.returncode == 0 and meta.stdout.strip():
            parts = meta.stdout.strip().splitlines()[0].split("\x1f")
            if len(parts) == 3:
                status = parts[0].strip() or "Idle"
                len_raw = parts[1].strip()
                pos_raw = parts[2].strip()
                if len_raw:
                    dur_sec = max(0.0, float(len_raw) / 1_000_000.0)
                if pos_raw:
                    pos_sec = max(0.0, float(pos_raw) / 1_000_000.0)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass

    # Fallback to `playerctl position` (seconds) only if metadata didn't include {{position}}
    if pos_sec is None:
        try:
            pos_res = subprocess.run(
                [*base, "position"],
                capture_output=True,
                text=True,
                timeout=2.5,
                check=False,
            )
            if pos_res.returncode == 0 and pos_res.stdout.strip():
                pos_sec = max(0.0, float(pos_res.stdout.strip().splitlines()[0]))
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass

    final_pos = pos_sec if pos_sec is not None else 0.0
    if dur_sec > 0.0:
        final_pos = min(final_pos, dur_sec)
    return (final_pos, dur_sec, status)


def send_player_command(action: str, player: Optional[str] = None) -> bool:
    """Run a playerctl transport command ('play-pause', 'next', 'previous', '10+', '10-')."""
    if action in ("10+", "10-"):
        pos, dur, _ = get_playback_progress(player=player)
        delta = 10.0 if action == "10+" else -10.0
        target = max(0.0, pos + delta)
        if dur > 0.0:
            target = min(target, dur)
        return seek_to_position(target, player=player)

    if action not in ("play-pause", "next", "previous"):
        return False

    cmds = []
    if player:
        cmds.append(["playerctl", "--player", player, action])
    cmds.append(["playerctl", action])

    for cmd in cmds:
        try:
            res = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
                check=False,
            )
            if res.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False


def seek_to_position(seconds: float, player: Optional[str] = None) -> bool:
    """Seek the active player to an absolute position in seconds."""
    target = f"{max(0.0, seconds):.2f}"
    cmds = []
    if player:
        cmds.append(["playerctl", "--player", player, "position", target])
    cmds.append(["playerctl", "position", target])

    for cmd in cmds:
        try:
            res = subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=2,
                check=False,
            )
            if res.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    return False
