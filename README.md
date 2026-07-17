https://youtu.be/q-WV2cm_ejg?list=RDq-WV2cm_ejg# Music Downloader

A Streamlit web app that downloads music from YouTube, Spotify, and SoundCloud as high-quality MP3 files.

## Requirements

- **Python 3.10+**
- **ffmpeg** installed and available on your system PATH

### Install ffmpeg

| OS            | Command                                                                      |
| ------------- | ---------------------------------------------------------------------------- |
| macOS         | `brew install ffmpeg`                                                        |
| Ubuntu/Debian | `sudo apt install ffmpeg`                                                    |
| Windows       | Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to PATH |

## Setup

```bash
pip install -r requirements.txt
```

> **Note:** The first Spotify download may take slightly longer as spotdl verifies its ffmpeg integration.

## Run

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`.

## Usage

1. Paste a YouTube, Spotify, or SoundCloud URL into the input box
2. The app auto-detects the source and displays a badge
3. Choose or confirm the save folder (default: `~/Music/Downloads`)
4. Click **Download**
5. View progress and download history in the app

## Supported URL Formats

| Platform         | Example                                 |
| ---------------- | --------------------------------------- |
| YouTube          | `https://youtube.com/watch?v=...`       |
| YouTube short    | `https://youtu.be/...`                  |
| YouTube Music    | `https://music.youtube.com/...`         |
| Spotify track    | `https://open.spotify.com/track/...`    |
| Spotify album    | `https://open.spotify.com/album/...`    |
| Spotify playlist | `https://open.spotify.com/playlist/...` |
| SoundCloud       | `https://soundcloud.com/artist/track`   |

## Project Structure

```
MP3DownLoader/
├── app.py                  # Streamlit entry point
├── downloader/
│   ├── __init__.py
│   ├── engine.py           # URL detection + download dispatch
│   ├── youtube.py          # yt-dlp Python API wrapper
│   ├── spotify.py          # spotdl subprocess wrapper
│   └── soundcloud.py       # scdl subprocess wrapper
├── history.py              # JSON-based download history
├── requirements.txt
└── download_history.json   # Auto-created at runtime
```
