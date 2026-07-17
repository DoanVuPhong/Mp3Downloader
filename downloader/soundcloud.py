"""SoundCloud downloader using yt-dlp (native SoundCloud support)."""

from __future__ import annotations

import os

# Module-level setting: set from app.py sidebar
soundcloud_client_id: str | None = None


def download_soundcloud(url: str, output_dir: str, progress_callback=None) -> dict:
    """Download audio from a SoundCloud URL using yt-dlp directly.

    Args:
        url: SoundCloud track/set URL.
        output_dir: Directory to save the MP3 file(s).
        progress_callback: Optional callable(percent: float, message: str).

    Returns:
        dict with keys: filename (str|None), status ('ok'|'error'), error (str|None).
    """
    try:
        import yt_dlp
    except ImportError:
        return {
            "filename": None,
            "status": "error",
            "error": "yt-dlp is not installed. Run: pip install yt-dlp",
        }

    title_holder: list[str] = []

    def _progress_hook(d: dict) -> None:
        status = d.get("status")
        filename = d.get("filename", "")
        if status == "downloading":
            downloaded = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            percent = (downloaded / total * 100.0) if total > 0 else 0.0
            if progress_callback:
                progress_callback(percent, filename)
        elif status == "finished":
            if progress_callback:
                progress_callback(100.0, filename)
            # Capture title from filename (fallback for MaxDownloadsReached)
            if filename and not title_holder:
                base = os.path.splitext(os.path.basename(filename))[0]
                title_holder.append(base)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "0",  # best VBR quality
            }
        ],
        "progress_hooks": [_progress_hook],
        # ── Single-track safeguards ──────────────────────────────────────────
        # Prevent downloading entire sets/playlists when URL contains /sets/
        "noplaylist": True,
        # Hard cap: never download more than one item regardless of URL type
        "max_downloads": 1,
        # ── Output hygiene ───────────────────────────────────────────────────
        "quiet": True,
        "no_warnings": True,
    }

    # Pass client_id if available (fixes client_id extraction failures)
    if soundcloud_client_id:
        ydl_opts["extractor_args"] = {
            "soundcloud": {"client_id": [soundcloud_client_id]}
        }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if info and info.get("_type") == "playlist":
                entries = info.get("entries") or []
                title = entries[0].get("title", "unknown") if entries else "unknown"
            else:
                title = (info or {}).get("title", "unknown")
            title_holder.append(title)

    except yt_dlp.utils.MaxDownloadsReached:
        # Expected when max_downloads=1 caps a playlist — download succeeded
        pass
    except Exception as exc:
        error_msg = str(exc)
        if "client id" in error_msg.lower() or "client_id" in error_msg.lower():
            error_msg = (
                "SoundCloud client ID extraction failed. "
                "Please provide your OAuth token in Settings → SoundCloud → OAuth Token. "
                "Get it from browser DevTools: open soundcloud.com, Network tab, "
                "filter 'api-v2', copy 'oauth_token' from any request URL."
            )
        return {"filename": None, "status": "error", "error": error_msg}

    filename = os.path.join(output_dir, f"{title_holder[0] if title_holder else 'unknown'}.mp3")
    return {"filename": filename, "status": "ok", "error": None}
