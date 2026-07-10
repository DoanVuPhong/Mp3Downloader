"""YouTube downloader using the yt-dlp Python API."""

from __future__ import annotations

import os


def download_youtube(url: str, output_dir: str, progress_callback=None) -> dict:
    """Download audio from a YouTube URL and convert to MP3.

    Args:
        url: YouTube video/playlist URL.
        output_dir: Directory to save the MP3 file.
        progress_callback: Optional callable(percent: float, filename: str).
            percent is 0.0–100.0; filename is the current output path.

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
        if progress_callback is None:
            return
        status = d.get("status")
        filename = d.get("filename", "")
        if status == "downloading":
            downloaded = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            percent = (downloaded / total * 100.0) if total > 0 else 0.0
            progress_callback(percent, filename)
        elif status == "finished":
            progress_callback(100.0, filename)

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
        # Suppress console output — errors are captured via exception
        "quiet": True,
        "no_warnings": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            # For playlists, info is a container; grab first entry title
            if info and info.get("_type") == "playlist":
                entries = info.get("entries") or []
                title = entries[0].get("title", "unknown") if entries else "unknown"
            else:
                title = (info or {}).get("title", "unknown")
            title_holder.append(title)

        filename = os.path.join(output_dir, f"{title_holder[0] if title_holder else 'unknown'}.mp3")
        return {"filename": filename, "status": "ok", "error": None}

    except Exception as exc:
        return {"filename": None, "status": "error", "error": str(exc)}
