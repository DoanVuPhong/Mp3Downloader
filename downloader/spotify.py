"""Spotify downloader — fetches track metadata then downloads audio via yt-dlp."""

from __future__ import annotations

import os
import re
from urllib.parse import urlparse

import requests


def _is_single_track(url: str) -> bool:
    """Return True only if *url* is a Spotify single-track URL."""
    try:
        path = urlparse(url.strip()).path or ""
    except Exception:
        return False
    # Valid: /track/abc123 or /intl-xx/track/abc123
    parts = [p for p in path.split("/") if p]
    return "track" in parts


def _extract_track_meta(url: str) -> dict | None:
    """Scrape Spotify's embed/oEmbed endpoint for track title and artist.

    Returns dict with 'title' and 'artist', or None on failure.
    """
    # Spotify oEmbed is a public, stable API — no auth required.
    oembed_url = f"https://open.spotify.com/oembed?url={url}"
    try:
        resp = requests.get(oembed_url, timeout=15, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        resp.raise_for_status()
        data = resp.json()
        # oEmbed returns title like "Song Name - Artist Name" or just the title
        raw_title = data.get("title", "")
        # Try to split "Title - Artist" pattern (Spotify convention)
        # But the embed title format can vary; we'll use the full string as search query
        return {"query": raw_title, "title": raw_title}
    except Exception:
        pass

    # Fallback: scrape og:title from the page
    try:
        resp = requests.get(url, timeout=15, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        resp.raise_for_status()
        # Extract <title> or og:title
        match = re.search(
            r'<meta\s+(?:property|name)=["\']og:title["\']\s+content=["\'](.+?)["\']',
            resp.text,
            re.IGNORECASE,
        )
        if match:
            return {"query": match.group(1), "title": match.group(1)}
        match = re.search(r"<title>(.+?)</title>", resp.text, re.IGNORECASE)
        if match:
            title = match.group(1).replace(" | Spotify", "").strip()
            return {"query": title, "title": title}
    except Exception:
        pass

    return None


def download_spotify(url: str, output_dir: str, progress_callback=None) -> dict:
    """Download audio from a Spotify track URL.

    Extracts track metadata via Spotify's oEmbed API, then searches and
    downloads the matching audio from YouTube Music using yt-dlp.

    Args:
        url: Spotify single track URL only.
        output_dir: Directory to save the MP3 file.
        progress_callback: Optional callable(percent: float, message: str).

    Returns:
        dict with keys: filename (str|None), status ('ok'|'error'), error (str|None).
    """
    if not _is_single_track(url):
        return {
            "filename": None,
            "status": "error",
            "error": (
                "Only single track URLs are supported. "
                "Please paste a Spotify track URL (e.g. open.spotify.com/track/...)."
            ),
        }

    try:
        import yt_dlp
    except ImportError:
        return {
            "filename": None,
            "status": "error",
            "error": "yt-dlp is not installed. Run: pip install yt-dlp",
        }

    # Step 1: Get track metadata from Spotify
    if progress_callback:
        progress_callback(None, "Fetching track info from Spotify...")

    meta = _extract_track_meta(url)
    if not meta or not meta.get("query"):
        return {
            "filename": None,
            "status": "error",
            "error": "Could not retrieve track info from Spotify. Check the URL.",
        }

    search_query = meta["query"]
    if progress_callback:
        progress_callback(None, f"Searching YouTube Music for: {search_query}")

    # Step 2: Download from YouTube Music via yt-dlp search
    finished_filename: list[str] = []

    def _progress_hook(d: dict) -> None:
        status = d.get("status")
        filename = d.get("filename", "")
        if status == "downloading":
            downloaded = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            percent = (downloaded / total * 100.0) if total > 0 else 0.0
            if progress_callback is not None:
                progress_callback(percent, f"Downloading: {os.path.basename(filename)}")
        elif status == "finished":
            finished_filename.append(filename)
            if progress_callback is not None:
                progress_callback(100.0, "Converting to MP3...")

    # Use ytmusic search for better music matching
    ydl_opts = {
        "format": (
            "bestaudio[ext=webm]/bestaudio[ext=m4a]/"
            "bestaudio/best[acodec!=none]/best"
        ),
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "0",
            }
        ],
        "progress_hooks": [_progress_hook],
        "noplaylist": True,
        "max_downloads": 1,
        "quiet": True,
        "no_warnings": True,
        "default_search": "ytsearch",
        # JS runtime for YouTube signature decryption
        "js_runtimes": {"node": {}},
    }

    # Use cookies.txt if available (same as YouTube downloader)
    _app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cookies_file = os.path.join(_app_dir, "cookies.txt")
    if os.path.isfile(cookies_file):
        ydl_opts["cookiefile"] = cookies_file

    try:
        # Search YouTube Music with the track query
        search_url = f"ytsearch1:{search_query}"
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(search_url, download=True)

        if finished_filename:
            base, _ = os.path.splitext(finished_filename[0])
            final_filename = base + ".mp3"
        else:
            title = "unknown"
            if info:
                # info might be a search result wrapper
                entries = info.get("entries")
                if entries:
                    title = entries[0].get("title", "unknown")
                else:
                    title = info.get("title", "unknown")
            safe_title = yt_dlp.utils.sanitize_filename(title)
            final_filename = os.path.join(output_dir, f"{safe_title}.mp3")

        return {"filename": final_filename, "status": "ok", "error": None}

    except yt_dlp.utils.MaxDownloadsReached:
        if finished_filename:
            base, _ = os.path.splitext(finished_filename[0])
            final_filename = base + ".mp3"
            return {"filename": final_filename, "status": "ok", "error": None}
        return {"filename": None, "status": "error", "error": "Download did not complete."}

    except Exception as exc:
        return {"filename": None, "status": "error", "error": str(exc)}
