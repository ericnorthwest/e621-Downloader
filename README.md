# e621 Downloader

Desktop tool for syncing content from [e621.net](https://e621.net) to a self-hosted [e621ng](https://github.com/danbooru/e621ng) instance.

## Features

- **Prepare** — Download posts from e621.net matching specified tags, package each as a ZIP archive with metadata (post ID, rating, source, MD5, tags).
- **Import** — Scan local ZIP archives, check which ones already exist on your e621ng instance (by MD5), and upload selected ones.
- **Thread-safe background workers** — GUI stays responsive during downloads and uploads.
- **Dark theme** — Styled in the classic e621 blue/orange palette.

## Requirements

- Python 3.13+
- [uv](https://github.com/astral-sh/uv) for dependency management (recommended)

## Installation

```bash
# Clone the repository
git clone <your-repo-url>
cd e621-Downloader

# Create virtual environment and install dependencies
uv sync

# Copy environment template
cp .env.example .env
# Edit .env with your credentials
```

## Usage

```bash
uv run -m e621_downloader
```

Or if installed:

```bash
e621-downloader
```

## Configuration

Copy `.env.example` to `.env` and fill in your credentials:

| Variable | Description |
|---|---|
| `E621_ORIG_USER` | Your e621.net username |
| `E621_ORIG_KEY` | Your e621.net API key |
| `E621_PROXY` | Proxy URL (e.g. `http://127.0.0.1:1080`) |
| `E621_PROXY_ENABLED` | `true` or `false` |
| `LOCAL_E621_URL` | Your e621ng instance URL |
| `LOCAL_E621_USER` | e621ng admin login |
| `LOCAL_E621_KEY` | e621ng API key |

## Project Structure

```
e621_downloader/
├── __init__.py          # Package metadata
├── __main__.py          # Entry point
├── config.py            # Configuration (dataclass, env vars)
├── status.py            # Thread-safe status tracker
├── utils.py             # Tag/path utilities
├── services/
│   ├── client.py        # e621.net API client
│   ├── downloader.py    # Prepare/download logic
│   └── importer_svc.py  # Import/upload logic
├── workers/
│   ├── prepare_worker.py   # QThread worker for downloads
│   └── import_worker.py    # QThread worker for uploads
├── models/
│   └── archive.py           # ArchiveInfo dataclass
├── windows/
│   └── main_window.py       # PySide6 main window
└── styles/
    └── theme.qss              # Dark theme stylesheet
```

## Development

```bash
# Install dev dependencies
uv sync --all-extras

# Run linter
uv run ruff check e621_downloader/

# Run tests
uv run pytest tests/ -v
```

## License

Private — for personal use only.
