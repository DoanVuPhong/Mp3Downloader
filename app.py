"""Streamlit Music Downloader — YouTube, Spotify, SoundCloud."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

# Fix SSL certificate issues for curl_cffi (used by spotdl)
# Uses combined bundle: certifi + Windows system certs (includes corporate CA)
_ca_bundle = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cacert_combined.pem")
if os.path.isfile(_ca_bundle):
    os.environ["CURL_CA_BUNDLE"] = _ca_bundle
    os.environ["REQUESTS_CA_BUNDLE"] = _ca_bundle
    os.environ["SSL_CERT_FILE"] = _ca_bundle
else:
    try:
        import certifi
        os.environ.setdefault("CURL_CA_BUNDLE", certifi.where())
        os.environ.setdefault("REQUESTS_CA_BUNDLE", certifi.where())
    except ImportError:
        pass

# Add ffmpeg to PATH if not already available
_DEFAULT_FFMPEG_DIR = r"C:\ffmpeg\bin"
if os.path.isdir(_DEFAULT_FFMPEG_DIR):
    os.environ["PATH"] = _DEFAULT_FFMPEG_DIR + os.pathsep + os.environ.get("PATH", "")

import streamlit as st

from downloader.engine import detect_source, download
from history import add_entry, clear_history, get_history

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Music Downloader",
    page_icon="🎵",
    layout="centered",
)

# ---------------------------------------------------------------------------
# Default download directory
# ---------------------------------------------------------------------------
DEFAULT_DOWNLOAD_DIR = str(Path.home() / "Music" / "Downloads")

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------
def _init_state() -> None:
    if "dl" not in st.session_state:
        # Shared mutable dict — background thread writes here,
        # main thread reads here. Works because dict is shared by reference.
        st.session_state["dl"] = {
            "running": False,
            "status": None,    # 'ok' | 'error'
            "message": "",
            "filename": None,
            "progress": 0.0,   # 0.0–100.0 for YouTube; -1 = indeterminate
            "log": "",         # last status line from spotdl/scdl
        }

_init_state()
dl = st.session_state["dl"]  # shorthand reference

# ---------------------------------------------------------------------------
# Source badge helpers
# ---------------------------------------------------------------------------
SOURCE_META = {
    "youtube":    ("🎬", "YouTube",    "#FF0000"),
    "spotify":    ("🎵", "Spotify",    "#1DB954"),
    "soundcloud": ("☁️", "SoundCloud", "#FF5500"),
    "unknown":    ("❓", "Unknown",    "#888888"),
}


def _badge(source: str) -> str:
    icon, label, colour = SOURCE_META.get(source, SOURCE_META["unknown"])
    return (
        f'<span style="background:{colour};color:#fff;padding:2px 10px;'
        f'border-radius:12px;font-size:0.8em;font-weight:600;">'
        f"{icon} {label}</span>"
    )

# ---------------------------------------------------------------------------
# Background download thread
# ---------------------------------------------------------------------------
def _run_download(url: str, output_dir: str, state: dict, yt_cookies_browser: str | None = None, yt_cookies_file: str | None = None) -> None:
    """Run in a background thread; updates the shared state dict throughout."""

    def _progress(percent, filename_or_msg):
        if percent is not None:
            state["progress"] = float(percent)
        if filename_or_msg:
            state["log"] = str(filename_or_msg)

    try:
        result = download(
            url, output_dir, progress_callback=_progress,
            yt_cookies_browser=yt_cookies_browser,
            yt_cookies_file=yt_cookies_file,
        )

        state["status"] = result.get("status", "error")
        state["filename"] = result.get("filename")
        state["message"] = result.get("error") or ""

        if result.get("status") == "ok":
            source = result.get("source", "unknown")
            filename = result.get("filename") or ""
            track_name = os.path.basename(filename).removesuffix(".mp3") if filename else url
            add_entry(track_name=track_name, source=source, file_path=filename)
    except Exception as exc:
        state["status"] = "error"
        state["message"] = f"Unexpected error: {exc}"
        state["filename"] = None
    finally:
        state["running"] = False

# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------
st.title("🎵 Music Downloader")
st.caption("Download MP3s from YouTube, Spotify, and SoundCloud.")

# --- Sidebar: output folder ---
with st.sidebar:
    st.header("⚙️ Settings")
    output_dir = st.text_input(
        "Save folder",
        value=DEFAULT_DOWNLOAD_DIR,
        help="Absolute or relative path where MP3 files will be saved.",
    )
    st.divider()
    st.subheader("FFmpeg")
    ffmpeg_path = st.text_input(
        "FFmpeg bin folder",
        value=_DEFAULT_FFMPEG_DIR,
        help="Path to the folder containing ffmpeg.exe (e.g. C:\\ffmpeg\\bin).",
    )
    if ffmpeg_path.strip() and os.path.isdir(ffmpeg_path.strip()):
        os.environ["PATH"] = ffmpeg_path.strip() + os.pathsep + os.environ.get("PATH", "")
    st.divider()
    st.subheader("YouTube")
    yt_auth_method = st.radio(
        "Bot-check bypass",
        options=["None", "Browser cookies", "Cookies file"],
        horizontal=True,
        help="Required when YouTube shows 'Sign in to confirm you're not a bot'.",
    )
    yt_cookies_browser: str | None = None
    yt_cookies_file: str | None = None
    if yt_auth_method == "Browser cookies":
        yt_cookies_browser = st.selectbox(
            "Browser",
            options=["chrome", "firefox", "edge", "safari", "brave", "opera"],
            index=0,
            help="yt-dlp will read the browser's YouTube cookies automatically.",
        )
    elif yt_auth_method == "Cookies file":
        yt_cookies_file = st.text_input(
            "cookies.txt path",
            placeholder=r"C:\Users\you\cookies.txt",
            help=(
                "Export a Netscape-format cookies.txt from your browser using an extension "
                "such as 'Get cookies.txt LOCALLY', then paste the path here."
            ),
        ).strip() or None
        if yt_cookies_file and not os.path.isfile(yt_cookies_file):
            st.warning("File not found — check the path.")
            yt_cookies_file = None
    st.divider()
    st.subheader("SoundCloud")
    sc_client_id = st.text_input(
        "Client ID (optional)",
        help=(
            "Required if SoundCloud downloads fail with 'Unable to extract client id'. "
            "Get yours from browser DevTools: Network tab \u2192 filter 'api-v2.soundcloud.com' "
            "\u2192 copy the 'client_id' parameter from any request URL."
        ),
    )
    if sc_client_id.strip():
        import downloader.soundcloud as _sc_mod
        _sc_mod.soundcloud_client_id = sc_client_id.strip()

# --- URL input ---
url_input = st.text_input(
    "Paste a URL",
    placeholder="https://youtube.com/watch?v=...  or  open.spotify.com/...  or  soundcloud.com/...",
)


def _validate_output_dir(path: str) -> str | None:
    """Validate and resolve output directory. Returns error message or None."""
    if not path.strip():
        return "Please specify a save folder."
    resolved = os.path.realpath(os.path.expanduser(path.strip()))
    # Block paths that try to escape via .. or look suspicious
    if ".." in os.path.relpath(resolved, os.getcwd()):
        pass  # allow absolute paths outside cwd — user controls this
    # Basic sanity: must be an absolute path after resolution
    if not os.path.isabs(resolved):
        return "Please provide a valid absolute path."
    return None

# Auto-detect source and show badge
if url_input.strip():
    detected = detect_source(url_input.strip())
    st.markdown(_badge(detected), unsafe_allow_html=True)
    st.write("")  # spacing

# --- Download button ---
download_btn = st.button(
    "⬇️ Download",
    disabled=dl["running"],
    use_container_width=True,
    type="primary",
)

if download_btn:
    # Validate inputs
    dir_error = _validate_output_dir(output_dir)
    if not url_input.strip():
        st.warning("Please paste a URL.")
    elif dir_error:
        st.warning(dir_error)
    elif detect_source(url_input.strip()) == "unknown":
        st.warning(
            "Could not detect source. Supported: YouTube, Spotify, SoundCloud."
        )
    elif dl["running"]:
        st.info("A download is already in progress.")
    else:
        # Reset shared state
        dl["running"] = True
        dl["status"] = None
        dl["message"] = ""
        dl["filename"] = None
        dl["progress"] = 0.0
        dl["log"] = ""

        resolved_dir = os.path.realpath(os.path.expanduser(output_dir.strip()))
        thread = threading.Thread(
            target=_run_download,
            args=(url_input.strip(), resolved_dir, dl),
            kwargs={"yt_cookies_browser": yt_cookies_browser, "yt_cookies_file": yt_cookies_file},
            daemon=True,
        )
        thread.start()
        st.rerun()

# --- Progress display ---
if dl["running"]:
    source_running = detect_source(url_input.strip()) if url_input.strip() else "unknown"
    with st.status("Downloading…", expanded=True):
        progress_value = dl["progress"]
        log_line = dl["log"]

        if source_running in ("youtube", "soundcloud"):
            # Both use yt-dlp and report real percentage (0–100)
            pct = min(max(float(progress_value), 0.0), 100.0) / 100.0
            st.progress(pct, text=f"{int(pct * 100)}%")
            if log_line:
                st.caption(log_line[-120:])
        else:
            # Spotify (indeterminate — spotdl doesn't report %)
            st.progress(0.0, text="Processing…")
            if log_line:
                st.caption(log_line[-120:])
            else:
                st.caption("Waiting for spotdl…")

    # Poll: wait briefly then rerun to pick up worker thread updates
    time.sleep(1)
    st.rerun()

# --- Result notification ---
if dl["status"] == "ok":
    filename = dl["filename"] or ""
    label = os.path.basename(filename) if filename else "file"
    st.success(f"✅ Downloaded: **{label}**")
    if filename:
        st.caption(f"Saved to: {filename}")

elif dl["status"] == "error":
    msg = dl["message"] or "Unknown error."
    # Surface tool-missing errors with install hint
    if "not found" in msg.lower() or "not installed" in msg.lower():
        st.error(f"🔧 {msg}")
    elif "unsupported url" in msg.lower():
        st.warning(f"⚠️ {msg}")
    elif "sign in" in msg.lower() or "not a bot" in msg.lower() or "cookies" in msg.lower():
        _app_dir_hint = os.path.dirname(os.path.abspath(__file__))
        st.error(
            "🤖 YouTube requires authentication.\n\n"
            "**Fix:** Export `cookies.txt` from Chrome using the "
            "*Get cookies.txt LOCALLY* extension, then place it at:\n\n"
            f"`{os.path.join(_app_dir_hint, 'cookies.txt')}`\n\n"
            "Or use the sidebar → YouTube → Auto/cookies.txt section for instructions."
        )
    else:
        st.error(f"❌ Download failed: {msg}")

# ---------------------------------------------------------------------------
# Download History
# ---------------------------------------------------------------------------
st.divider()
st.subheader("📜 Download History")

history = get_history()

if not history:
    st.info("No downloads yet.")
else:
    import pandas as pd  # bundled with Streamlit

    df = pd.DataFrame(
        history,
        columns=["track_name", "source", "timestamp", "file_path"],
    )
    df.rename(
        columns={
            "track_name": "Track Name",
            "source": "Source",
            "timestamp": "Timestamp",
            "file_path": "File Path",
        },
        inplace=True,
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    if st.button("🗑️ Clear History", type="secondary"):
        clear_history()
        st.rerun()
