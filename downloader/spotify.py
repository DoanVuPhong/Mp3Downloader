"""Spotify downloader using the spotdl subprocess."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from urllib.parse import urlparse

# Ensure child processes inherit SSL cert config
_ca_bundle = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cacert_combined.pem")
if os.path.isfile(_ca_bundle):
    os.environ["CURL_CA_BUNDLE"] = _ca_bundle
    os.environ["REQUESTS_CA_BUNDLE"] = _ca_bundle
    os.environ["SSL_CERT_FILE"] = _ca_bundle


def _is_single_track(url: str) -> bool:
    """Return True only if *url* is a Spotify single-track URL."""
    try:
        path = urlparse(url.strip()).path or ""
    except Exception:
        return False
    # Valid: /track/abc123 or /intl-xx/track/abc123
    parts = [p for p in path.split("/") if p]
    return "track" in parts


def download_spotify(url: str, output_dir: str, progress_callback=None) -> dict:
    """Download audio from a Spotify URL using spotdl.

    Args:
        url: Spotify single track URL only.
        output_dir: Directory to save the MP3 file.
        progress_callback: Optional callable(percent: float, message: str).
            spotdl doesn't expose reliable percentage — this emits indeterminate
            status messages (percent=None) as lines are parsed.

    Returns:
        dict with keys: filename (str|None), status ('ok'|'error'), error (str|None).
    """
    # ── Single-track safeguard ───────────────────────────────────────────────
    # Only allow single track URLs — reject albums/playlists to stay consistent
    # with YouTube/SoundCloud (max 1 song per download action).
    if not _is_single_track(url):
        return {
            "filename": None,
            "status": "error",
            "error": (
                "Only single track URLs are supported. "
                "Please paste a Spotify track URL (e.g. open.spotify.com/track/...)."
            ),
        }

    spotdl_bin = shutil.which("spotdl")
    if spotdl_bin is None:
        return {
            "filename": None,
            "status": "error",
            "error": "spotdl not found. Run: pip install spotdl",
        }

    # Snapshot existing files before download so we can detect new ones
    before = _list_mp3s(output_dir)

    output_template = os.path.join(output_dir, "{artists} - {title}.{output-ext}")
    cmd = [
        spotdl_bin,
        "download",
        url,
        "--output",
        output_template,
        "--format",
        "mp3",
        "--bitrate",
        "auto",
        "--headless",
    ]

    downloaded_name: list[str] = []
    error_lines: list[str] = []

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,  # line-buffered — reduces UI stalling
        )

        for line in proc.stdout:  # type: ignore[union-attr]
            line = line.rstrip()
            if progress_callback is not None:
                progress_callback(None, line)

            # spotdl prints: Downloaded "Song Name"
            match = re.search(r'Downloaded\s+"(.+?)"', line, re.IGNORECASE)
            if match:
                downloaded_name.append(match.group(1))

            # Collect error indicators
            if any(kw in line.lower() for kw in ("error", "no results", "failed", "exception")):
                error_lines.append(line)

        proc.wait(timeout=300)  # 5-minute timeout for a single track
    except subprocess.TimeoutExpired:
        proc.kill()
        return {
            "filename": None,
            "status": "error",
            "error": "Download timed out (exceeded 5 minutes). Please try again.",
        }
    except FileNotFoundError:
        return {
            "filename": None,
            "status": "error",
            "error": "spotdl executable not found. Run: pip install spotdl",
        }
    except Exception as exc:
        return {"filename": None, "status": "error", "error": str(exc)}

    if proc.returncode != 0:
        error_msg = "; ".join(error_lines) if error_lines else f"spotdl exited with code {proc.returncode}"
        return {"filename": None, "status": "error", "error": error_msg}

    # Determine filename from new files in output_dir
    after = _list_mp3s(output_dir)
    new_files = [f for f in after if f not in before]
    filename = new_files[0] if new_files else (
        os.path.join(output_dir, f"{downloaded_name[0]}.mp3") if downloaded_name else None
    )

    return {"filename": filename, "status": "ok", "error": None}


def _list_mp3s(directory: str) -> set[str]:
    """Return absolute paths of all MP3 files in *directory* (non-recursive)."""
    if not os.path.isdir(directory):
        return set()
    return {
        os.path.join(directory, f)
        for f in os.listdir(directory)
        if f.lower().endswith(".mp3")
    }
