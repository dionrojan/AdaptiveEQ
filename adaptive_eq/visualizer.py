"""Real-time system audio spectrum analyzer using PipeWire/PulseAudio monitor + NumPy FFT."""

from __future__ import annotations

import subprocess
import threading
from typing import Callable, Optional

import numpy as np

SAMPLE_RATE = 44100
CHUNK_SAMPLES = 1024
NUM_BANDS = 24


def _default_monitor_source() -> str:
    """Resolve the default PipeWire/PulseAudio monitor source name."""
    try:
        res = subprocess.run(
            ["pactl", "get-default-sink"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        sink = res.stdout.strip()
        if res.returncode == 0 and sink:
            return f"{sink}.monitor"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "@DEFAULT_MONITOR@"


class AudioSpectrumMonitor:
    """Streams live system audio via parec and computes smoothed log-spaced FFT bands."""

    def __init__(
        self,
        on_bands: Callable[[list[float]], None],
        num_bands: int = NUM_BANDS,
    ) -> None:
        self._on_bands = on_bands
        self._num_bands = num_bands
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._proc: Optional[subprocess.Popen[bytes]] = None

        # Precompute Hann window and logarithmic frequency bin edges (40 Hz .. 14 kHz)
        self._window = np.hanning(CHUNK_SAMPLES).astype(np.float32)
        freqs = np.fft.rfftfreq(CHUNK_SAMPLES, d=1.0 / SAMPLE_RATE)
        edges = np.geomspace(40.0, 14000.0, num_bands + 1)
        self._band_slices: list[np.ndarray] = []
        for i in range(num_bands):
            mask = (freqs >= edges[i]) & (freqs < edges[i + 1])
            indices = np.where(mask)[0]
            if len(indices) == 0:
                nearest = int(np.argmin(np.abs(freqs - edges[i])))
                indices = np.array([nearest], dtype=np.int64)
            self._band_slices.append(indices)

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        proc = self._proc
        if proc is not None and proc.poll() is None:
            proc.terminate()

    def _run(self) -> None:
        source = _default_monitor_source()
        cmd = [
            "parec",
            f"--device={source}",
            "--format=float32le",
            f"--rate={SAMPLE_RATE}",
            "--channels=1",
            "--latency-msec=25",
        ]
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            return

        chunk_bytes = CHUNK_SAMPLES * 4  # float32 = 4 bytes
        smoothed = np.zeros(self._num_bands, dtype=np.float32)

        try:
            assert self._proc.stdout is not None
            while not self._stop_event.is_set():
                raw = self._proc.stdout.read(chunk_bytes)
                if not raw or len(raw) < chunk_bytes:
                    break

                samples = np.frombuffer(raw, dtype=np.float32)
                spectrum = np.abs(np.fft.rfft(samples * self._window)) / (CHUNK_SAMPLES / 2.0)

                raw_bands = np.empty(self._num_bands, dtype=np.float32)
                for i, idxs in enumerate(self._band_slices):
                    # Convert magnitude to normalized 0..1 scale (log compression for sharp spikes)
                    mag = float(np.mean(spectrum[idxs]))
                    db = 20.0 * np.log10(mag + 1e-6)
                    # Map roughly -65 dB .. -12 dB -> 0.0 .. 1.0
                    raw_bands[i] = max(0.0, min(1.0, (db + 65.0) / 53.0))

                # Fast attack for sharp transients, smooth decay for fluid motion
                attack = raw_bands > smoothed
                smoothed[attack] = smoothed[attack] * 0.35 + raw_bands[attack] * 0.65
                smoothed[~attack] = smoothed[~attack] * 0.80 + raw_bands[~attack] * 0.20

                self._on_bands(smoothed.tolist())
        finally:
            if self._proc is not None and self._proc.poll() is None:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
