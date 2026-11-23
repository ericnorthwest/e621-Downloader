"""Application configuration loaded from environment variables or .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_BASE_DIR = Path(__file__).resolve().parent.parent
DOWNLOADS_DIR: Path = _BASE_DIR / "Downloads"
TMP_DIR: Path = _BASE_DIR / "tmp"

# ---------------------------------------------------------------------------
# HTTP constants
# ---------------------------------------------------------------------------

USER_AGENT: str = "LocalSyncScriptFlask/1.0 (by Nexy)"

# ---------------------------------------------------------------------------
# Category mapping: e621 tag category -> Danbooru/e621ng integer ID
# ---------------------------------------------------------------------------

CATEGORY_MAPPING: dict[str, int] = {
    "artist": 1,
    "copyright": 3,
    "character": 4,
    "species": 5,
    "general": 0,
    "meta": 0,
    "lore": 0,
}

# ---------------------------------------------------------------------------
# Application config dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AppConfig:
    """Immutable configuration loaded from environment variables."""

    # e621.net credentials
    orig_user: str
    orig_key: str

    # Proxy
    proxy: str | None = None
    proxy_enabled: bool = False

    # Local e621ng instance
    local_url: str = "http://127.0.0.1:3000"
    local_user: str = "admin"
    local_key: str = ""


def _optional_str(val: str | None) -> str | None:
    """Return *val* stripped, or ``None`` if empty."""
    if val is None:
        return None
    cleaned = val.strip()
    return cleaned if cleaned else None


def get_config() -> AppConfig:
    """Build and return the application configuration.

    Falls back to empty strings when .env is not present.
    """
    orig_user = _optional_str(os.getenv("E621_ORIG_USER")) or ""
    orig_key = _optional_str(os.getenv("E621_ORIG_KEY")) or ""

    proxy_raw = _optional_str(os.getenv("E621_PROXY"))
    proxy_enabled = os.getenv("E621_PROXY_ENABLED", "true").strip().lower() == "true"
    proxy = proxy_raw if proxy_enabled else None

    local_url = _optional_str(os.getenv("LOCAL_E621_URL")) or "http://127.0.0.1:3000"
    local_user = _optional_str(os.getenv("LOCAL_E621_USER")) or "admin"
    local_key = _optional_str(os.getenv("LOCAL_E621_KEY")) or ""

    return AppConfig(
        orig_user=orig_user,
        orig_key=orig_key,
        proxy=proxy,
        proxy_enabled=proxy_enabled,
        local_url=local_url,
        local_user=local_user,
        local_key=local_key,
    )


def get_defaults() -> dict:
    """Return default values for populating the initial UI state.

    Kept for backwards compatibility with UI code that expects keyword args.
    """
    cfg = get_config()
    return {
        "default_orig_user": cfg.orig_user,
        "default_orig_key": cfg.orig_key,
        "default_proxy": cfg.proxy or "http://127.0.0.1:1080",
        "default_proxy_enabled": cfg.proxy_enabled,
        "default_local_url": cfg.local_url,
        "default_local_user": cfg.local_user,
        "default_local_key": cfg.local_key,
    }
