"""Central application controller connecting playerctl, genre lookup, cache, and EasyEffects."""

from __future__ import annotations

import threading
from typing import Callable, Optional

from adaptive_eq.cache import TrackCache
from adaptive_eq.eq import (
    BAND_LABELS,
    PROFILES,
    EasyEffectsEngine,
    compute_preamp,
    map_genre_to_profile,
)
from adaptive_eq.genre import resolve_genre
from adaptive_eq.player import (
    TrackInfo,
    get_current_track,
    get_playback_progress,
    list_players,
    seek_to_position,
    send_player_command,
)


class AdaptiveEQController:
    """Thread-safe state coordinator for track detection, EQ switching, and overrides."""

    def __init__(self, cache: TrackCache, engine: EasyEffectsEngine) -> None:
        self._cache = cache
        self._engine = engine
        self._lock = threading.Lock()

        self.track: Optional[TrackInfo] = None
        self.genre: Optional[str] = None
        self.genre_source: str = "unknown"
        self.auto_eq: bool = True
        self.active_profile: str = "Flat"
        self.gains: list[float] = list(PROFILES["Flat"].gains)
        self.preamp: float = PROFILES["Flat"].preamp
        self.has_override: bool = False
        self.selected_source: str = "auto"
        self._undo_stack: list[tuple[str, list[float], float]] = []
        self._redo_stack: list[tuple[str, list[float], float]] = []
        self._on_change: Optional[Callable[[], None]] = None
        self._on_source_change: Optional[Callable[[str], None]] = None

    def _snapshot_locked(self) -> tuple[str, list[float], float]:
        return (self.active_profile, list(self.gains), self.preamp)

    def _push_undo_locked(self) -> None:
        snap = self._snapshot_locked()
        if not self._undo_stack or self._undo_stack[-1] != snap:
            self._undo_stack.append(snap)
            if len(self._undo_stack) > 50:
                self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _restore_snapshot_locked(self, snap: tuple[str, list[float], float]) -> None:
        profile, gains, preamp = snap
        self.active_profile = profile
        self.gains = list(gains)
        self.preamp = preamp
        if profile in PROFILES:
            self._engine.apply_profile(profile)
        else:
            self._engine.apply_custom(self.gains, self.preamp)

    def undo(self) -> bool:
        with self._lock:
            if not self._undo_stack:
                return False
            self._redo_stack.append(self._snapshot_locked())
            snap = self._undo_stack.pop()
            self._restore_snapshot_locked(snap)
            return True

    def redo(self) -> bool:
        with self._lock:
            if not self._redo_stack:
                return False
            self._undo_stack.append(self._snapshot_locked())
            snap = self._redo_stack.pop()
            self._restore_snapshot_locked(snap)
            return True

    def set_on_change(self, callback: Optional[Callable[[], None]]) -> None:
        self._on_change = callback

    def set_on_source_change(self, callback: Optional[Callable[[str], None]]) -> None:
        self._on_source_change = callback

    def set_selected_source(self, source: str) -> dict:
        target = (source or "auto").strip()
        with self._lock:
            self.selected_source = target
        if self._on_source_change is not None:
            self._on_source_change(target)

        current = get_current_track(None if target == "auto" else target)
        if current is not None:
            self.on_track_change(current)
        elif self._on_change is not None:
            self._on_change()
        return self.get_state()

    def _active_player(self) -> Optional[str]:
        if self.selected_source != "auto":
            return self.selected_source
        return self.track.player if self.track else None

    def on_track_change(self, track: TrackInfo) -> None:
        if self.selected_source != "auto" and track.player != self.selected_source:
            return

        same_track = (
            self.track is not None and self.track.track_key == track.track_key
        )
        if same_track:
            with self._lock:
                self.track = track
            if self._on_change is not None:
                self._on_change()
            return

        genre, source = resolve_genre(track, cache=self._cache)
        override = self._cache.get_override(track)

        with self._lock:
            self.track = track
            self.genre = genre
            self.genre_source = source
            self.has_override = override is not None

            if self.auto_eq:
                self._apply_for_current_locked(override)

        if self._on_change is not None:
            self._on_change()

        label = f"{genre} ({source})" if genre else "unknown"
        print(
            f"[{track.player}] {track.status}: {track.display_name} "
            f"| genre: {label} -> EQ: {self.active_profile}"
        )

    def media_control(self, action: str) -> bool:
        return send_player_command(action, player=self._active_player())

    def seek(self, seconds: float) -> bool:
        return seek_to_position(seconds, player=self._active_player())

    def get_progress(self) -> tuple[float, float, str]:
        return get_playback_progress(player=self._active_player())

    def _apply_for_current_locked(
        self,
        override: Optional[tuple[Optional[str], Optional[list[float]]]],
    ) -> None:
        if override is not None:
            ovr_profile, ovr_gains = override
            if ovr_gains is not None and len(ovr_gains) == len(BAND_LABELS):
                self.gains = [float(g) for g in ovr_gains]
                self.preamp = compute_preamp(self.gains)
                self.active_profile = ovr_profile or "Custom"
                self._engine.apply_custom(self.gains, self.preamp)
                return
            if ovr_profile and ovr_profile in PROFILES:
                prof = PROFILES[ovr_profile]
                self.active_profile = prof.name
                self.gains = list(prof.gains)
                self.preamp = prof.preamp
                self._engine.apply_profile(prof.name)
                return

        target = map_genre_to_profile(self.genre)
        prof = PROFILES[target]
        self.active_profile = prof.name
        self.gains = list(prof.gains)
        self.preamp = prof.preamp
        self._engine.apply_profile(prof.name)

    def set_auto_eq(self, enabled: bool) -> dict:
        with self._lock:
            self.auto_eq = bool(enabled)
            if self.auto_eq and self.track is not None:
                override = self._cache.get_override(self.track)
                self._apply_for_current_locked(override)
        return self.get_state()

    def select_profile(self, profile_name: str) -> dict:
        if profile_name not in PROFILES:
            raise ValueError(f"Unknown profile: {profile_name}")
        prof = PROFILES[profile_name]
        with self._lock:
            if self.active_profile == prof.name and self.gains == list(prof.gains):
                return self.get_state()
            self._push_undo_locked()
            self.active_profile = prof.name
            self.gains = list(prof.gains)
            self.preamp = prof.preamp
            self._engine.apply_profile(prof.name)
        return self.get_state()

    def set_custom_gains(self, gains: list[float]) -> dict:
        if len(gains) != len(BAND_LABELS):
            raise ValueError(f"Expected {len(BAND_LABELS)} band gains")
        cleaned = [max(-12.0, min(12.0, round(float(g), 1))) for g in gains]
        preamp = compute_preamp(cleaned)
        with self._lock:
            if self.active_profile == "Custom" and self.gains == cleaned:
                return self.get_state()
            self._push_undo_locked()
            self.active_profile = "Custom"
            self.gains = cleaned
            self.preamp = preamp
            self._engine.apply_custom(cleaned, preamp)
        return self.get_state()

    def save_override(self) -> dict:
        with self._lock:
            if self.track is None:
                return self.get_state()
            profile = self.active_profile if self.active_profile in PROFILES else None
            gains = self.gains if profile is None else None
            self._cache.set_override(
                self.track,
                profile=profile,
                gains=gains,
                genre=self.genre or "Unknown",
            )
            self.has_override = True
        return self.get_state()

    def clear_override(self) -> dict:
        with self._lock:
            if self.track is not None:
                self._cache.clear_override(self.track)
            self._push_undo_locked()
            self.has_override = False
            self._apply_for_current_locked(None)
        return self.get_state()

    def get_state(self) -> dict:
        unique_tracks, total_plays = self._cache.get_summary()
        top_genres = self._cache.get_top_genres(1)
        top_genre = (
            {"genre": top_genres[0][0], "plays": top_genres[0][2]}
            if top_genres
            else None
        )
        with self._lock:
            track_dict = (
                {
                    "player": self.track.player,
                    "status": self.track.status,
                    "artist": self.track.artist,
                    "title": self.track.title,
                    "album": self.track.album,
                    "display_name": self.track.display_name,
                }
                if self.track
                else None
            )
            return {
                "track": track_dict,
                "genre": self.genre,
                "genre_source": self.genre_source,
                "auto_eq": self.auto_eq,
                "active_profile": self.active_profile,
                "gains": list(self.gains),
                "preamp": self.preamp,
                "has_override": self.has_override,
                "band_labels": BAND_LABELS,
                "profiles": list(PROFILES.keys()),
                "easyeffects_running": self._engine.is_running(),
                "selected_source": self.selected_source,
                "available_sources": list_players(),
                "summary": {
                    "unique_tracks": unique_tracks,
                    "total_plays": total_plays,
                    "top_genre": top_genre,
                },
            }

    def get_stats(self) -> dict:
        unique_tracks, total_plays = self._cache.get_summary()
        genres = [
            {"genre": g, "tracks": tc, "plays": tp}
            for g, tc, tp in self._cache.get_top_genres(10)
        ]
        tracks = [
            {
                "artist": a,
                "title": t,
                "genre": g,
                "plays": p,
                "last_played_at": ts,
            }
            for a, t, g, p, ts in self._cache.get_top_tracks(15)
        ]
        return {
            "unique_tracks": unique_tracks,
            "total_plays": total_plays,
            "top_genres": genres,
            "top_tracks": tracks,
        }
