"""YouTube downloader using the yt-dlp Python API."""

from __future__ import annotations

import os

# Default cookies.txt location: place a cookies.txt file in the app root directory
# to authenticate automatically without any UI configuration.
_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_COOKIES_FILE = os.path.join(_APP_DIR, "cookies.txt")


def download_youtube(
    url: str,
    output_dir: str,
    progress_callback=None,
    cookies_from_browser: str | None = None,
    cookies_file: str | None = None,
) -> dict:
    """Download audio from a single YouTube video URL and convert to MP3.

    Args:
        url: YouTube video URL (single track only; playlists are intentionally ignored).
        output_dir: Directory to save the MP3 file.
        progress_callback: Optional callable(percent: float, filename: str).
            percent is 0.0–100.0; filename is the current output path.
        cookies_from_browser: Browser name to extract cookies from, e.g. 'chrome',
            'firefox', 'edge', 'safari'. Pass None to skip.
        cookies_file: Path to a Netscape cookies.txt file. Used when
            cookies_from_browser is None or as a fallback.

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

    # Capture the actual on-disk filename reported by yt-dlp after post-processing.
    # yt-dlp sanitizes titles (removes '/', ':', '?', etc.) so we cannot reconstruct
    # the filename from the title string — we must read it from the hook.
    finished_filename: list[str] = []

    def _progress_hook(d: dict) -> None:
        status = d.get("status")
        filename = d.get("filename", "")
        if status == "downloading":
            downloaded = d.get("downloaded_bytes") or 0
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            percent = (downloaded / total * 100.0) if total > 0 else 0.0
            if progress_callback is not None:
                progress_callback(percent, filename)
        elif status == "finished":
            # 'filename' here is the pre-post-processing file (e.g. .webm/.m4a).
            # Store it; we'll derive the final .mp3 path below.
            finished_filename.append(filename)
            if progress_callback is not None:
                progress_callback(100.0, filename)

    ydl_opts = {
        # Robust fallback chain — tried left to right:
        #   1. bestaudio webm/m4a (audio-only stream, ideal)
        #   2. bestaudio any ext  (audio-only, any container)
        #   3. best with audio track (muxed video+audio — FFmpeg extracts audio)
        #   4. absolute fallback: whatever is available
        # Since we always convert to MP3 via FFmpeg, any format works.
        "format": (
            "bestaudio[ext=webm]/bestaudio[ext=m4a]/"
            "bestaudio/best[acodec!=none]/best"
        ),
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "0",  # best VBR quality
            }
        ],
        "progress_hooks": [_progress_hook],
        # ── Single-video safeguards ──────────────────────────────────────────
        # Prevent downloading the whole playlist when the URL contains ?list=…
        "noplaylist": True,
        # Hard cap: never download more than one item regardless of URL type
        "max_downloads": 1,
        # ── Output hygiene ───────────────────────────────────────────────────
        # Suppress console output — errors are captured via exception
        "quiet": True,
        "no_warnings": True,
        # ── JS runtime for YouTube signature decryption ───────────────────────
        "js_runtimes": {"node": {}},
    }

    # ── Authentication (bypass bot-detection) ────────────────────────────────
    # Priority: explicit browser > explicit file > auto-detected cookies.txt
    if cookies_from_browser:
        ydl_opts["cookiesfrombrowser"] = (cookies_from_browser.lower(),)
    elif cookies_file and os.path.isfile(cookies_file):
        ydl_opts["cookiefile"] = cookies_file
    elif os.path.isfile(DEFAULT_COOKIES_FILE):
        ydl_opts["cookiefile"] = DEFAULT_COOKIES_FILE

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)

        # Derive the final .mp3 filename from what yt-dlp actually wrote.
        # The post-processor replaces the original extension with .mp3.
        if finished_filename:
            base, _ = os.path.splitext(finished_filename[0])
            final_filename = base + ".mp3"
        else:
            # Fallback: reconstruct from info title (sanitized the same way yt-dlp does)
            title = (info or {}).get("title", "unknown") if info else "unknown"
            # Apply the same basic sanitization yt-dlp uses on Windows/POSIX
            safe_title = yt_dlp.utils.sanitize_filename(title)
            final_filename = os.path.join(output_dir, f"{safe_title}.mp3")

        return {"filename": final_filename, "status": "ok", "error": None}

    except yt_dlp.utils.MaxDownloadsReached:
        # Raised when max_downloads cap is hit — this is expected normal exit
        if finished_filename:
            base, _ = os.path.splitext(finished_filename[0])
            final_filename = base + ".mp3"
            return {"filename": final_filename, "status": "ok", "error": None}
        return {"filename": None, "status": "error", "error": "Download did not complete."}

    except Exception as exc:
        return {"filename": None, "status": "error", "error": str(exc)}
