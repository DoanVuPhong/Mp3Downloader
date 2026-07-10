"""Thread-safe JSON-backed download history."""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone

HISTORY_FILE = "download_history.json"
_lock = threading.Lock()


def load_history() -> list[dict]:
    """Load history from JSON. Returns [] if file missing or corrupt."""
    if not os.path.isfile(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
        return []
    except (json.JSONDecodeError, OSError):
        return []


def add_entry(track_name: str, source: str, file_path: str) -> None:
    """Append a new entry with an ISO 8601 timestamp to the history file."""
    entry = {
        "track_name": track_name,
        "source": source,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "file_path": file_path or "",
    }
    with _lock:
        history = load_history()
        history.append(entry)
        _write_history(history)


def clear_history() -> None:
    """Delete all history entries."""
    with _lock:
        _write_history([])


def get_history() -> list[dict]:
    """Return history sorted newest-first."""
    with _lock:
        history = load_history()
    return list(reversed(history))


def _write_history(history: list[dict]) -> None:
    """Write history list to the JSON file (must be called under _lock)."""
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as fh:
            json.dump(history, fh, ensure_ascii=False, indent=2)
    except OSError as exc:
        # Non-fatal — history is best-effort persistence
        pass
