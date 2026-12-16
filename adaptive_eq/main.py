"""CLI entry point for AdaptiveEQ (playerctl + genre lookup + cache + EasyEffects + Web UI)."""

from __future__ import annotations

import argparse
import threading
import webbrowser

from adaptive_eq.cache import TrackCache
from adaptive_eq.controller import AdaptiveEQController
from adaptive_eq.eq import EasyEffectsEngine
from adaptive_eq.player import watch_tracks
from adaptive_eq.web_ui import create_server


def main() -> None:
    parser = argparse.ArgumentParser(description="AdaptiveEQ automatic Linux equalizer")
    parser.add_argument("--port", type=int, default=8765, help="Web UI port (default: 8765)")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not open the web UI automatically in a browser",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run without starting the web UI server (terminal-only mode)",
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

        server = create_server(controller, port=args.port)
        url = f"http://127.0.0.1:{args.port}"
        print(f"AdaptiveEQ running! Web UI available at {url} (Ctrl+C to stop)")

        if not args.no_browser:
            webbrowser.open(url)

        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    main()
