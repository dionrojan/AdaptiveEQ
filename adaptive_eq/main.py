"""CLI entry point for AdaptiveEQ (playerctl + genre lookup + cache + EasyEffects + Qt UI)."""

from __future__ import annotations

import argparse
import sys
import threading
from typing import Optional

from adaptive_eq.cache import TrackCache
from adaptive_eq.controller import AdaptiveEQController
from adaptive_eq.eq import EasyEffectsEngine
from adaptive_eq.player import watch_tracks


class _ListenerRunner:
    """Manages the background playerctl watcher and restarts it on source change."""

    def __init__(self, controller: AdaptiveEQController) -> None:
        self._controller = controller
        self._lock = threading.Lock()
        self._stop_event: Optional[threading.Event] = None

    def start(self, source: str = "auto") -> None:
        with self._lock:
            if self._stop_event is not None:
                self._stop_event.set()
            stop_event = threading.Event()
            self._stop_event = stop_event

        player = None if source == "auto" else source
        threading.Thread(
            target=watch_tracks,
            args=(self._controller.on_track_change,),
            kwargs={"player": player, "stop_event": stop_event},
            daemon=True,
        ).start()

    def stop(self) -> None:
        with self._lock:
            if self._stop_event is not None:
                self._stop_event.set()


def main() -> None:
    parser = argparse.ArgumentParser(description="AdaptiveEQ automatic Linux equalizer")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run without any UI (terminal-only mode)",
    )
    args = parser.parse_args()

    engine = EasyEffectsEngine()
    engine.ensure_service()

    with TrackCache() as cache:
        controller = AdaptiveEQController(cache=cache, engine=engine)

        if args.headless:
            print("AdaptiveEQ running in headless mode... (Ctrl+C to stop)")
            watch_tracks(controller.on_track_change)
            return

        runner = _ListenerRunner(controller)
        controller.set_on_source_change(runner.start)
        runner.start(controller.selected_source)

        from adaptive_eq.qt_ui import run_qt_app

        try:
            sys.exit(run_qt_app(controller))
        finally:
            runner.stop()


if __name__ == "__main__":
    main()
