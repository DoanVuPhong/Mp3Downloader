---
title: "Streamlit Music Downloader — YouTube, Spotify, SoundCloud"
description: "Desktop/web app using Streamlit + yt-dlp + spotdl + scdl for high-quality MP3 downloads"
status: completed
priority: P1
effort: 6h
branch: feature/music-downloader-app
tags: [streamlit, yt-dlp, spotdl, scdl, mp3, downloader, python]
created: 2026-07-10
impacted-areas:
  - streamlit_ui
  - download_engine
  - history_persistence
---

# Music Downloader App — Implementation Plan

## Overview

Build a Streamlit web app that downloads music from YouTube, Spotify, and SoundCloud as high-quality MP3 files. The app auto-detects URL source, runs downloads in background threads, shows progress, and persists download history.

## Architecture

```
MP3DownLoader/
├── app.py                  # Streamlit entry point
├── downloader/
│   ├── __init__.py
│   ├── engine.py           # Download orchestrator (URL detection + dispatch)
│   ├── youtube.py          # yt-dlp Python API wrapper
│   ├── spotify.py          # spotdl subprocess wrapper
│   └── soundcloud.py       # scdl subprocess wrapper
├── history.py              # JSON-based download history
├── requirements.txt        # Python dependencies
├── download_history.json   # Auto-created at runtime
└── README.md               # Setup & run instructions
```

## Research Summary

### yt-dlp (YouTube)

- **Embedding**: Use `yt_dlp.YoutubeDL` Python API directly (no subprocess needed)
- **Best quality MP3**: `format: 'bestaudio/best'` + postprocessor `FFmpegExtractAudio` with `preferredcodec: 'mp3'` and `preferredquality: '0'` (VBR best)
- **Progress tracking**: Native `progress_hooks` callback — provides `status`, `downloaded_bytes`, `total_bytes`, `filename`
- **Output template**: `outtmpl` option controls filename/path
- **URL patterns**: `youtube.com/watch`, `youtu.be/`, `youtube.com/playlist`, `music.youtube.com`

### spotdl (Spotify)

- **Invocation**: subprocess — `spotdl download <url> --format mp3 --bitrate 320k --output <path>/{artists} - {title}.{output-ext}`
- **Auth**: Uses built-in Spotify client credentials (no user auth needed for public URLs)
- **Quality**: Max 128kbps from YouTube source (256kbps with YT Music Premium). Using `--bitrate 320k` will _upconvert_ — use `--bitrate auto` to keep original quality
- **Deps**: Requires ffmpeg; optionally Deno
- **URL patterns**: `open.spotify.com/track`, `/album`, `/playlist`, `/artist`

### scdl (SoundCloud)

- **Invocation**: subprocess — `scdl -l <url> --onlymp3 --path <path>`
- **Note**: As of v3, scdl is a wrapper around yt-dlp
- **Deps**: Requires ffmpeg
- **URL patterns**: `soundcloud.com/`

---

## Phase 1: Project Scaffold & Dependencies

**Effort**: 30 min  
**Owner**: Developer  
**File Ownership**: `requirements.txt`, `README.md`

### Tasks

- [ ] **1.1** Create `requirements.txt` with:
  ```
  streamlit>=1.35.0
  yt-dlp>=2024.0.0
  spotdl>=4.2.0
  scdl>=3.0.0
  ```
- [ ] **1.2** Create `README.md` with setup instructions:
  - Python 3.10+ required
  - `pip install -r requirements.txt`
  - ffmpeg must be installed and on PATH (link to install guides per OS)
  - Run with `streamlit run app.py`
  - Note: first Spotify download may take longer (spotdl downloads ffmpeg if missing)

### Success Criteria

- `pip install -r requirements.txt` succeeds
- All three CLI tools importable/callable

---

## Phase 2: Download Engine — URL Detection & yt-dlp

**Effort**: 1.5h  
**Owner**: Developer  
**File Ownership**: `downloader/__init__.py`, `downloader/engine.py`, `downloader/youtube.py`

### Tasks

- [ ] **2.1** Create `downloader/__init__.py` (empty)
- [ ] **2.2** Create `downloader/engine.py` — URL detection + dispatch:

  ```python
  def detect_source(url: str) -> str:
      """Return 'youtube' | 'spotify' | 'soundcloud' | 'unknown'"""
  ```

  - YouTube patterns: `youtube.com`, `youtu.be`, `music.youtube.com`
  - Spotify patterns: `open.spotify.com`
  - SoundCloud patterns: `soundcloud.com`
  - Return `'unknown'` for anything else

  ```python
  def download(url: str, output_dir: str, progress_callback=None) -> dict:
      """Dispatch to correct downloader. Returns {source, filename, status, error}"""
  ```

- [ ] **2.3** Create `downloader/youtube.py` — yt-dlp Python API:

  ```python
  def download_youtube(url: str, output_dir: str, progress_callback=None) -> dict:
  ```

  - Use `yt_dlp.YoutubeDL` with options:
    - `format`: `'bestaudio/best'`
    - `postprocessors`: `[{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '0'}]`
    - `outtmpl`: `os.path.join(output_dir, '%(title)s.%(ext)s')`
    - `progress_hooks`: `[callback_wrapper]` — translate yt-dlp progress dict to normalized `(percent, filename)` and call `progress_callback`
  - Extract `info_dict['title']` for the filename to return
  - Wrap in try/except, return `{status: 'error', error: str(e)}` on failure

### Success Criteria

- `detect_source()` correctly classifies 10+ test URLs
- YouTube download produces an MP3 file with best quality
- Progress callback fires with 0→100% range

---

## Phase 3: Download Engine — Spotify & SoundCloud

**Effort**: 1h  
**Owner**: Developer  
**File Ownership**: `downloader/spotify.py`, `downloader/soundcloud.py`

### Tasks

- [ ] **3.1** Create `downloader/spotify.py` — spotdl subprocess wrapper:

  ```python
  def download_spotify(url: str, output_dir: str, progress_callback=None) -> dict:
  ```

  - Command: `spotdl download <url> --output "<output_dir>/{artists} - {title}.{output-ext}" --format mp3 --bitrate auto`
  - Use `subprocess.Popen` with `stdout=PIPE, stderr=STDOUT, text=True`
  - Parse stdout lines for progress indicators (spotdl prints `Downloaded "Song Name"` on completion)
  - If progress_callback: emit indeterminate progress (spotdl doesn't expose % to stdout reliably — use a pulsing/spinner approach)
  - Capture the output filename from spotdl stdout (parse `Downloaded "..."` or list new files in output_dir)
  - Handle errors: non-zero return code, "No results found", etc.

- [ ] **3.2** Create `downloader/soundcloud.py` — scdl subprocess wrapper:

  ```python
  def download_soundcloud(url: str, output_dir: str, progress_callback=None) -> dict:
  ```

  - Command: `scdl -l <url> --onlymp3 --path <output_dir> --hide-progress`
  - Use `subprocess.Popen` with `stdout=PIPE, stderr=STDOUT, text=True`
  - Parse output for track name
  - Handle errors similarly

- [ ] **3.3** Wire both into `engine.py` dispatch function

### Success Criteria

- Spotify track URL downloads as MP3 to specified dir
- SoundCloud track URL downloads as MP3 to specified dir
- Errors (invalid URL, missing tool) return structured error dict

---

## Phase 4: Download History

**Effort**: 30 min  
**Owner**: Developer  
**File Ownership**: `history.py`

### Tasks

- [ ] **4.1** Create `history.py`:

  ```python
  HISTORY_FILE = "download_history.json"

  def load_history() -> list[dict]:
      """Load history from JSON. Return [] if file missing/corrupt."""

  def add_entry(track_name: str, source: str, file_path: str) -> None:
      """Append entry with timestamp to history file."""

  def get_history() -> list[dict]:
      """Return history sorted newest-first."""
  ```

  - Each entry: `{"track_name": str, "source": str, "timestamp": str (ISO8601), "file_path": str}`
  - Thread-safe: use `threading.Lock` since downloads run in background
  - Handle corrupt JSON gracefully (reset to empty list)

### Success Criteria

- History persists across app restarts
- Concurrent writes don't corrupt the file

---

## Phase 5: Streamlit UI

**Effort**: 2h  
**Owner**: Developer  
**File Ownership**: `app.py`

### Tasks

- [ ] **5.1** Page config & layout:
  - `st.set_page_config(page_title="Music Downloader", page_icon="🎵", layout="centered")`
  - Title + subtitle
  - Sidebar for settings (output folder)

- [ ] **5.2** Input section:
  - `st.text_input("Paste URL")` — for YouTube / Spotify / SoundCloud links
  - `st.text_input("Save folder", value=default_download_dir)` — editable path; default to `~/Music/Downloads` or `./downloads`
  - Source auto-detection badge: display detected platform (YouTube/Spotify/SoundCloud) with an icon as user types
  - `st.button("Download")` — triggers download

- [ ] **5.3** Download execution with threading:
  - On button click, validate URL (non-empty, detected source ≠ unknown)
  - Create output dir if it doesn't exist
  - Use `threading.Thread` to run the download in background
  - Store thread state in `st.session_state` to avoid blocking
  - Use `st.status()` or `st.empty()` + `st.progress()` for progress display
  - For yt-dlp: real progress bar (0-100%)
  - For spotdl/scdl: indeterminate spinner with status messages
  - On completion: `st.success("Downloaded: filename.mp3")` or `st.error("Failed: reason")`
  - Add entry to download history on success

- [ ] **5.4** Download history section:
  - `st.subheader("Download History")`
  - Display as `st.dataframe()` or styled table with columns: Track Name, Source, Timestamp, File Path
  - Add a "Clear History" button
  - Show "No downloads yet" if empty

- [ ] **5.5** Error handling UX:
  - Invalid URL → `st.warning("Could not detect source. Supported: YouTube, Spotify, SoundCloud")`
  - Missing tool → `st.error("spotdl not found. Run: pip install spotdl")`
  - Network error → `st.error("Download failed: <message>")`
  - Empty folder path → `st.warning("Please specify a save folder")`

### Success Criteria

- App loads without errors via `streamlit run app.py`
- URL detection shows correct source badge
- Download runs without freezing the UI
- Progress indicator visible during download
- "Done" notification shows filename
- History table populated and persists

---

## Phase 6: Testing & Polish

**Effort**: 30 min  
**Owner**: Developer  
**File Ownership**: all files (read-only review)

### Tasks

- [ ] **6.1** Manual test matrix:

  | Test Case            | URL Type                        | Expected            |
  | -------------------- | ------------------------------- | ------------------- |
  | YouTube single video | `youtube.com/watch?v=...`       | MP3 in output dir   |
  | YouTube short link   | `youtu.be/...`                  | MP3 in output dir   |
  | Spotify track        | `open.spotify.com/track/...`    | MP3 in output dir   |
  | Spotify playlist     | `open.spotify.com/playlist/...` | Multiple MP3s       |
  | SoundCloud track     | `soundcloud.com/artist/track`   | MP3 in output dir   |
  | Invalid URL          | `https://example.com`           | Warning message     |
  | Empty URL            | (blank)                         | Validation error    |
  | Missing ffmpeg       | (uninstall ffmpeg)              | Clear error message |

- [ ] **6.2** Verify progress bar updates for YouTube downloads
- [ ] **6.3** Verify history persists after browser refresh
- [ ] **6.4** Verify output folder creation if non-existent

---

## Dependency Graph

```mermaid
flowchart LR
    P1[Phase 1: Scaffold] --> P2[Phase 2: YouTube Engine]
    P1 --> P3[Phase 3: Spotify + SC]
    P1 --> P4[Phase 4: History]
    P2 --> P5[Phase 5: Streamlit UI]
    P3 --> P5
    P4 --> P5
    P5 --> P6[Phase 6: Test & Polish]
```

Phases 2, 3, 4 can be done in parallel after Phase 1.

---

## Risk Register

| Risk                            | Impact                          | Mitigation                                                  |
| ------------------------------- | ------------------------------- | ----------------------------------------------------------- |
| ffmpeg not on PATH              | Downloads fail silently         | Check for ffmpeg at startup, show install instructions      |
| spotdl Spotify API rate limits  | Playlist downloads fail mid-way | Use spotdl's built-in retry (max_retries=3)                 |
| scdl deprecated / breaks        | SoundCloud downloads fail       | scdl v3 wraps yt-dlp; fallback to direct yt-dlp for SC URLs |
| Streamlit threading limitations | UI doesn't update progress      | Use `st.session_state` + periodic `st.rerun()` pattern      |
| Large playlists block UI        | User thinks app is frozen       | Show per-track progress, not just overall                   |

---

## CLI Syntax Reference (Quick Reference for Implementation)

### yt-dlp (Python API)

```python
ydl_opts = {
    'format': 'bestaudio/best',
    'outtmpl': '<output_dir>/%(title)s.%(ext)s',
    'postprocessors': [{
        'key': 'FFmpegExtractAudio',
        'preferredcodec': 'mp3',
        'preferredquality': '0',  # best VBR
    }],
    'progress_hooks': [hook_fn],
}
```

### spotdl (subprocess)

```bash
spotdl download "<url>" --output "<dir>/{artists} - {title}.{output-ext}" --format mp3 --bitrate auto
```

### scdl (subprocess)

```bash
scdl -l "<url>" --onlymp3 --path "<dir>" --hide-progress
```
