"""Genre-to-EQ profile mapping and EasyEffects preset controller."""

from __future__ import annotations

import json
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

BAND_LABELS = [
    "32Hz",
    "64Hz",
    "125Hz",
    "250Hz",
    "500Hz",
    "1kHz",
    "2kHz",
    "4kHz",
    "8kHz",
    "16kHz",
]

BAND_FREQS = [32.0, 64.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0]


@dataclass(frozen=True)
class EQProfile:
    name: str
    gains: tuple[float, ...]
    preamp: float


PROFILES: dict[str, EQProfile] = {
    "Flat": EQProfile("Flat", (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), 0.0),
    "Pop": EQProfile("Pop", (1.5, 2.0, 1.0, 0.0, -0.5, 0.5, 1.5, 2.5, 2.5, 1.5), -1.5),
    "Rock": EQProfile("Rock", (3.0, 2.5, 1.0, -1.0, -1.5, 0.5, 2.0, 3.0, 3.5, 2.5), -2.0),
    "Classical": EQProfile("Classical", (0.0, 0.5, 0.0, 0.0, 0.0, 0.5, 1.0, 1.5, 2.0, 1.5), -1.0),
    "Electronic": EQProfile("Electronic", (4.5, 3.5, 1.5, -1.0, -1.5, 0.5, 2.0, 3.5, 4.0, 2.5), -2.0),
    "Hip-Hop": EQProfile("Hip-Hop", (5.0, 4.5, 2.5, 0.0, -1.0, 0.0, 1.0, 2.0, 2.5, 1.5), -2.5),
    "Jazz": EQProfile("Jazz", (1.5, 1.5, 0.5, 1.0, 0.0, 1.0, 1.5, 1.0, 1.5, 1.0), -1.0),
    "Vocal": EQProfile("Vocal", (-2.0, -1.5, -0.5, 1.0, 2.5, 3.0, 2.5, 1.5, 0.5, -0.5), -1.5),
}

_GENRE_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("electronic", "dance", "edm", "techno", "house", "trance", "dubstep", "synth", "fitness"), "Electronic"),
    (("hip-hop", "hip hop", "rap", "trap", "r&b", "soul", "reggae", "funk"), "Hip-Hop"),
    (("classical", "orchestral", "symphony", "opera", "instrumental", "soundtrack", "new age", "piano"), "Classical"),
    (("jazz", "blues", "easy listening", "bossa", "lounge"), "Jazz"),
    (("rock", "alternative", "metal", "punk", "indie", "grunge", "hardcore"), "Rock"),
    (("vocal", "spoken", "comedy", "podcast", "audiobook", "hörspiele"), "Vocal"),
    (("pop", "j-pop", "k-pop", "korean", "anime", "folk", "country", "singer", "latin", "disco"), "Pop"),
]


def map_genre_to_profile(genre: Optional[str]) -> str:
    """Map a raw genre string (e.g. from iTunes) to one of our EQ profile names."""
    if not genre:
        return "Flat"
    normalized = genre.strip().lower()
    for keywords, profile_name in _GENRE_KEYWORDS:
        if any(kw in normalized for kw in keywords):
            return profile_name
    return "Flat"


def compute_preamp(gains: list[float] | tuple[float, ...]) -> float:
    """Compute negative headroom preamp to prevent clipping when boosting bands."""
    peak = max(gains) if gains else 0.0
    if peak <= 0.0:
        return 0.0
    return round(max(-12.0, -peak * 0.5), 1)


def build_easyeffects_preset(gains: list[float] | tuple[float, ...], preamp: float) -> dict:
    """Build an EasyEffects 8.x output preset dictionary for a 10-band equalizer."""
    bands_dict: dict[str, dict] = {}
    for idx, (freq, gain) in enumerate(zip(BAND_FREQS, gains)):
        bands_dict[f"band{idx}"] = {
            "frequency": freq,
            "gain": round(float(gain), 2),
            "mode": "RLC (BT)",
            "mute": False,
            "q": 1.4,
            "slope": "x1",
            "solo": False,
            "type": "Bell",
            "width": 4.0,
        }

    return {
        "output": {
            "blocklist": [],
            "equalizer#0": {
                "balance": 0.0,
                "bypass": False,
                "input-gain": round(float(preamp), 2),
                "left": bands_dict,
                "mode": "IIR",
                "num-bands": len(BAND_FREQS),
                "output-gain": 0.0,
                "pitch-left": 0.0,
                "pitch-right": 0.0,
                "right": bands_dict,
                "split-channels": False,
            },
            "plugins_order": ["equalizer#0"],
        }
    }


def _preset_slug(name: str) -> str:
    return "adaptiveeq-" + name.lower().replace(" ", "-").replace("_", "-")


class EasyEffectsEngine:
    """Writes EQ presets to EasyEffects' output directory and loads them via CLI."""

    def __init__(self, output_dir: Optional[Path] = None) -> None:
        self.output_dir = output_dir or (Path.home() / ".local" / "share" / "easyeffects" / "output")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._last_loaded: Optional[str] = None
        self._pending_slug: Optional[str] = None
        self._loader_lock = threading.Lock()
        self._loader_active = False
        self.ensure_presets_exist()

    def ensure_presets_exist(self) -> None:
        for profile in PROFILES.values():
            self._write_preset(_preset_slug(profile.name), profile.gains, profile.preamp)

    def _write_preset(
        self,
        slug: str,
        gains: list[float] | tuple[float, ...],
        preamp: float,
    ) -> Path:
        path = self.output_dir / f"{slug}.json"
        payload = build_easyeffects_preset(gains, preamp)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return path

    def is_running(self) -> bool:
        res = subprocess.run(
            ["pgrep", "-x", "easyeffects"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return res.returncode == 0

    def ensure_service(self) -> bool:
        """Start EasyEffects in background service mode if not already running."""
        if self.is_running():
            return True
        try:
            subprocess.Popen(
                ["easyeffects", "--service-mode"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except OSError:
            return False

    def apply_profile(self, profile_name: str) -> bool:
        profile = PROFILES.get(profile_name, PROFILES["Flat"])
        slug = _preset_slug(profile.name)
        self._write_preset(slug, profile.gains, profile.preamp)
        return self._load_preset(slug)

    def apply_custom(self, gains: list[float], preamp: Optional[float] = None) -> bool:
        if preamp is None:
            preamp = compute_preamp(gains)
        slug = _preset_slug("custom")
        self._write_preset(slug, gains, preamp)
        # Force reload even if custom was already active
        self._last_loaded = None
        return self._load_preset(slug)

    def _load_preset(self, slug: str) -> bool:
        """Schedule EasyEffects preset load in a single background worker (latest wins)."""
        if slug == self._last_loaded:
            return True
        with self._loader_lock:
            self._pending_slug = slug
            if self._loader_active:
                return True
            self._loader_active = True

        threading.Thread(target=self._run_loader, daemon=True).start()
        return True

    def _run_loader(self) -> None:
        while True:
            with self._loader_lock:
                slug = self._pending_slug
                self._pending_slug = None
                if slug is None:
                    self._loader_active = False
                    return
            try:
                res = subprocess.run(
                    ["easyeffects", "-l", slug],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                    check=False,
                )
                if res.returncode == 0:
                    self._last_loaded = slug
            except (OSError, subprocess.TimeoutExpired):
                pass
