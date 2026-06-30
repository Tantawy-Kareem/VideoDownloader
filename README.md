# VideoDownloader

A professional, modern desktop video downloader for Windows built with Python, PySide6, and yt-dlp.

> Supports **1000+ websites** — YouTube, Vimeo, TikTok, Twitter/X, Instagram, Facebook, Twitch, Dailymotion, SoundCloud, and hundreds more.

---

## ✨ Features

| Feature | Details |
|---|---|
| **Video Analysis** | Fetches title, thumbnail, duration, uploader, upload date, all available formats |
| **Download Types** | Video+Audio (merged), Video Only, Audio Only, Playlist, Channel |
| **Quality Selection** | 144p → 8K, Best, Worst, Custom format strings |
| **Audio Formats** | MP3, M4A, AAC, FLAC, WAV, OGG, OPUS with bitrate selection |
| **Progress** | Real-time progress bar, speed, ETA, size |
| **Queue Management** | Multiple concurrent downloads, Pause/Resume/Cancel/Retry, Move Up/Down |
| **Batch Download** | Import .txt / .csv files with URL lists |
| **Playlist Support** | Full playlists, selected items, entire channels |
| **History** | SQLite database, searchable, open-in-folder |
| **FFmpeg** | Auto-detect, auto-download, merging, conversion |
| **Subtitles** | Download & embed SRT subtitles |
| **Metadata/Chapters** | Embed metadata, thumbnail, and chapters |
| **Authentication** | Cookies.txt, browser cookies, username/password |
| **Proxy** | HTTP, SOCKS4, SOCKS5 proxy support |
| **Rate Limiting** | Configurable download speed cap |
| **Themes** | Dark (default), Light, System |
| **Update Checker** | GitHub release notifications |

---

## 📋 Requirements

- Python 3.10 or newer
- Windows 10/11 (64-bit)
- FFmpeg (optional but recommended — auto-downloadable from Settings)

---

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/your-username/VideoDownloader.git
cd VideoDownloader
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # macOS/Linux
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the Application

```bash
python main.py
```

---

## 🔨 Building the Windows Executable

### Prerequisites

```bash
pip install pyinstaller
```

### Build

```bash
# Generate a placeholder icon (replace with your own for production)
python generate_icon.py

# Build the .exe
python build.py
```

The compiled application will be in `dist/VideoDownloader/`. Zip that folder to distribute.

### Manual PyInstaller Command

```bash
pyinstaller VideoDownloader.spec --noconfirm
```

---

## 🏗 Project Structure

```
VideoDownloader/
│
├── main.py                         # Entry point
├── requirements.txt
├── build.py                        # Build helper
├── VideoDownloader.spec            # PyInstaller spec
├── generate_icon.py                # Icon generator
│
├── gui/                            # All UI code
│   ├── main_window.py              # QMainWindow
│   ├── widgets/
│   │   ├── url_input.py            # URL bar + Analyze button
│   │   ├── video_info_panel.py     # Thumbnail + metadata + options
│   │   ├── download_queue_widget.py # Queue table with progress
│   │   └── history_widget.py       # History table
│   ├── dialogs/
│   │   ├── settings_dialog.py      # Settings (tabbed)
│   │   └── batch_dialog.py         # Batch URL importer
│   └── styles/
│       └── theme_manager.py        # Dark / Light / System QSS
│
├── backend/                        # Business logic
│   ├── models.py                   # Data models (VideoInfo, DownloadItem, …)
│   ├── download_queue.py           # Queue manager with concurrency control
│   ├── history.py                  # SQLite history DB
│   └── workers/
│       ├── analyzer_worker.py      # yt-dlp metadata fetcher (QThread)
│       ├── download_worker.py      # yt-dlp downloader (QThread)
│       └── update_checker.py       # GitHub update checker (QThread)
│
├── settings/
│   └── app_settings.py             # QSettings wrapper
│
├── utils/
│   ├── logger.py                   # Rotating file logger
│   └── ffmpeg_utils.py             # FFmpeg detection & download
│
├── tests/
│   └── test_core.py                # Unit tests (pytest)
│
├── icons/                          # Application icons
├── assets/                         # Static assets
├── logs/                           # Runtime logs (auto-created)
├── downloads/                      # Default download folder
└── ffmpeg/                         # Bundled FFmpeg binaries (optional)
```

---

## ⚙️ Architecture

The app follows the **MVVM** pattern with Qt signals/slots:

```
View (GUI widgets)
  ↓ signals
Controller (MainWindow)
  ↓ calls
Model/Service (DownloadQueue, AnalyzerWorker)
  ↓ signals back
View updates
```

- **No UI blocking** — all I/O and downloads run in `QThread` workers
- **Clean separation** — `backend/` has zero imports from `gui/`
- **Type-annotated** throughout
- **Dataclasses** for all data models

---

## 🎨 Filename Templates

yt-dlp template variables you can use in Settings:

| Variable | Example Output |
|---|---|
| `%(title)s` | My Video Title |
| `%(uploader)s` | Channel Name |
| `%(upload_date)s` | 20240115 |
| `%(resolution)s` | 1920x1080 |
| `%(ext)s` | mp4 |
| `%(id)s` | dQw4w9WgXcQ |
| `%(playlist)s` | My Playlist |

Default: `%(title)s.%(ext)s`

---

## 🔒 Authentication

For private videos or age-restricted content:

1. **Cookies file** — Export cookies from your browser as `cookies.txt` (Netscape format) using an extension like [Get cookies.txt LOCALLY](https://chrome.google.com/webstore/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc)
2. **Browser cookies** — Select your browser in Settings → Authentication (Chrome, Firefox, Edge, etc.)
3. **Username/Password** — For sites that support direct login

---

## 🌐 Proxy Support

Enter proxy in Settings → Network:

```
http://proxy.example.com:8080
socks5://127.0.0.1:1080
socks4://proxy.example.com:1080
```

---

## 🧪 Running Tests

```bash
pip install pytest
pytest tests/ -v
```

---

## 📦 Dependencies

| Package | Purpose |
|---|---|
| `PySide6` | Qt6 GUI framework |
| `yt-dlp` | Video extraction & download engine |
| `PyInstaller` | Windows executable packaging |

FFmpeg is **not** a Python package — it's a system binary. The app can download it automatically from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds).

---

## 🛠 Troubleshooting

**"FFmpeg not found"**
→ Go to Settings → FFmpeg → Click "Download FFmpeg Automatically"

**"Unsupported URL"**
→ Update yt-dlp: `pip install --upgrade yt-dlp`

**Video is private / age-restricted**
→ Add browser cookies in Settings → Authentication

**Download is very slow**
→ Remove any Rate Limit setting in Settings → Network

**App crashes on startup**
→ Check `logs/errors.log` for details

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🙏 Credits

- [yt-dlp](https://github.com/yt-dlp/yt-dlp) — the download engine powering everything
- [FFmpeg](https://ffmpeg.org/) — for merging, converting, and processing media
- [PySide6](https://doc.qt.io/qtforpython-6/) — Qt6 Python bindings for the GUI
