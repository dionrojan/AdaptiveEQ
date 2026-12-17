"""CLI entry point for AdaptiveEQ (playerctl + genre lookup + cache + EasyEffects + Qt UI)."""

from __future__ import annotations

import argparse
import sys
import threading

from adaptive_eq.cache import TrackCache
from adaptive_eq.controller import AdaptiveEQController
from adaptive_eq.eq import EasyEffectsEngine
from adaptive_eq.player import watch_tracks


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

        listener_thread = threading.Thread(
            target=watch_tracks,
            args=(controller.on_track_change,),
            daemon=True,
        )
        listener_thread.start()

        from adaptive_eq.qt_ui import run_qt_app

        sys.exit(run_qt_app(controller))


if __name__ == "__main__":
    main()
