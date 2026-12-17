"""Genre lookup helpers using embedded tags and the free iTunes Search API."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from adaptive_eq.cache import TrackCache
from adaptive_eq.player import TrackInfo

_ITUNES_SEARCH_URL = "https://itunes.apple.com/search"
_USER_AGENT = "AdaptiveEQ/0.1 (Linux desktop project)"

_ARTIST_SUFFIX_RE = re.compile(r"\s*-\s*Topic$", re.IGNORECASE)
_TITLE_NOISE_RE = re.compile(
    r"\s*[\(\[]"
    r"(?:official\s+(?:music\s+)?(?:video|audio|lyric\s+video|visualizer)|"
    r"lyrics?|audio|visualizer|hd|4k|explicit|clean|remaster(?:ed)?(?:\s+\d{4})?)"
    r"[\)\]]",
    re.IGNORECASE,
)


def clean_metadata(artist: str, title: str) -> tuple[str, str]:
    """Strip YouTube/browser noise such as '- Topic' and '(Official Audio)'."""
    clean_artist = _ARTIST_SUFFIX_RE.sub("", artist.strip()).strip()
    clean_title = _TITLE_NOISE_RE.sub("", title.strip()).strip()
    return (clean_artist, clean_title)


def _itunes_query(term: str, timeout: float) -> Optional[str]:
    if not term:
        return None

    params = urllib.parse.urlencode(
        {
            "term": term,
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


def lookup_genre_itunes(
    artist: str,
    title: str,
    timeout: float = 5.0,
) -> Optional[str]:
    """Query the iTunes Search API (no key needed) and return primaryGenreName."""
    clean_artist, clean_title = clean_metadata(artist, title)
    query = " ".join(part for part in (clean_artist, clean_title) if part)
    if not query:
        return None

    genre = _itunes_query(query, timeout)
    if genre:
        return genre

    # Fallback: if full artist+title missed, try artist alone
    if clean_artist and clean_title:
        return _itunes_query(clean_artist, timeout)
    return None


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
