"""Download engine: URL detection and dispatch to platform-specific downloaders."""

from __future__ import annotations

import os
from urllib.parse import urlparse


def detect_source(url: str) -> str:
    """Return 'youtube' | 'spotify' | 'soundcloud' | 'unknown'."""
    try:
        hostname = urlparse(url.strip()).hostname or ""
    except Exception:
        return "unknown"

    hostname = hostname.lower()
    if hostname in ("youtube.com", "www.youtube.com", "youtu.be", "music.youtube.com", "m.youtube.com"):
        return "youtube"
    if hostname in ("open.spotify.com",):
        return "spotify"
    if hostname in ("soundcloud.com", "www.soundcloud.com", "m.soundcloud.com"):
        return "soundcloud"
    return "unknown"


def download(
    url: str,
    output_dir: str,
    progress_callback=None,
    yt_cookies_browser: str | None = None,
    yt_cookies_file: str | None = None,
) -> dict:
    """Dispatch to the correct downloader.

    Returns:
        dict with keys: source, filename, status ('ok'|'error'), error (str|None)
    """
    source = detect_source(url)

    # Resolve and validate output directory
    output_dir = os.path.realpath(os.path.expanduser(output_dir))
    try:
        os.makedirs(output_dir, exist_ok=True)
    except OSError as exc:
        return {
            "source": source,
            "filename": None,
            "status": "error",
            "error": f"Cannot create output directory '{output_dir}': {exc}",
        }

    if source == "youtube":
        from downloader.youtube import download_youtube
        result = download_youtube(
            url, output_dir, progress_callback,
            cookies_from_browser=yt_cookies_browser,
            cookies_file=yt_cookies_file,
        )
    elif source == "spotify":
        from downloader.spotify import download_spotify
        result = download_spotify(url, output_dir, progress_callback)
    elif source == "soundcloud":
        from downloader.soundcloud import download_soundcloud
        result = download_soundcloud(url, output_dir, progress_callback)
    else:
        return {
            "source": "unknown",
            "filename": None,
            "status": "error",
            "error": "Unsupported URL. Supported sources: YouTube, Spotify, SoundCloud.",
        }

    result["source"] = source
    return result
