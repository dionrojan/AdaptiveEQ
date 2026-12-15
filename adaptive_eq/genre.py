"""Genre lookup helpers using embedded tags and the free iTunes Search API."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from adaptive_eq.cache import TrackCache
from adaptive_eq.player import TrackInfo

_ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
_USER_AGENT = "AdaptiveEQ/0.1 (Linux desktop project)"


def lookup_genre_itunes(
    artist: str,
    title: str,
    timeout: float = 5.0,
) -> Optional[str]:
    """Query the iTunes Search API (no key needed) and return primaryGenreName."""
    query = " ".join(part.strip() for part in (artist, title) if part.strip())
    if not query:
        return None

    params = urllib.parse.urlencode(
        {
            "term": query,
            "entity": "song",
            "limit": 1,
        }
    )
    url = f"{_ITUNES_SEARCH_URL}?{params}"
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    results = data.get("results") or []
    if not results:
        return None

    genre = (results[0].get("primaryGenreName") or "").strip()
    return genre or None


def resolve_genre(
    track: TrackInfo,
    cache: Optional[TrackCache] = None,
) -> tuple[Optional[str], str]:
    """Return (genre, source) using playerctl tag, SQLite cache, then iTunes."""
    if track.genre:
        if cache is not None:
            cache.record_play(track, track.genre, "playerctl")
        return (track.genre, "playerctl")

    if cache is not None:
        cached = cache.get(track)
        if cached is not None:
            cached_genre, original_source = cached
            cache.record_play(track, cached_genre, original_source)
            return (cached_genre, "cache")

    itunes_genre = lookup_genre_itunes(track.artist, track.title)
    if itunes_genre:
        if cache is not None:
            cache.record_play(track, itunes_genre, "itunes")
        return (itunes_genre, "itunes")

    return (None, "unknown")
