"""Application configuration and default settings.

All configuration is local. Nothing here talks to a cloud service.
Runtime-editable settings live in the SQLite ``settings`` table
(see ``app.database.repository``); this module only holds paths and defaults.
"""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "YouTube Competitor Analyzer"
APP_SUBTITLE = "Local research dashboard for YouTube channels and videos"
APP_VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
DATA_DIR = Path(os.environ.get("YCA_DATA_DIR", BASE_DIR / "data"))
EXPORT_DIR = Path(os.environ.get("YCA_EXPORT_DIR", BASE_DIR / "exports"))
FRONTEND_DIR = APP_DIR / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"
TEMPLATE_DIR = FRONTEND_DIR / "templates"
DB_PATH = Path(os.environ.get("YCA_DB_PATH", DATA_DIR / "analyzer.db"))

for _d in (DATA_DIR, EXPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
HOST = os.environ.get("YCA_HOST", "127.0.0.1")
PORT = int(os.environ.get("YCA_PORT", "8420"))

# ---------------------------------------------------------------------------
# Extraction defaults (user-overridable from the Settings page)
# ---------------------------------------------------------------------------
DEFAULT_SETTINGS: dict[str, object] = {
    # How many recent videos to keep per channel.
    "max_videos": 30,
    # Fetch full per-video metadata (likes / comments / tags / exact date).
    # Without this, yt-dlp's fast "flat" listing has no like or comment counts.
    "deep_fetch": True,
    # Parallel yt-dlp workers for deep fetch. Keep low to stay polite.
    "deep_workers": 4,
    # Also scan the channel's /shorts tab so the Shorts ratio is reliable.
    "include_shorts_tab": True,
    # Socket timeout (seconds) handed to yt-dlp.
    "socket_timeout": 30,
    # Retries for a single extraction attempt.
    "retries": 2,
    # Revenue mode
    "revenue_mode": False,
    "global_rpm": 2.0,          # USD per 1000 monetised views (user supplied)
    "currency_code": "USD",
    "currency_rate": 1.0,        # 1 USD = N local currency (manual, never live)
    # Duration (seconds) at or below which a video counts as a Short when the
    # /shorts tab could not confirm it.
    "shorts_max_duration": 60,
}

# yt-dlp base options shared by every extraction call.
YTDLP_BASE_OPTS: dict[str, object] = {
    "quiet": True,
    "no_warnings": True,
    "noprogress": True,
    "skip_download": True,
    "ignoreerrors": False,
    "nocheckcertificate": False,
    # Never touch the user's browser cookies or account.
    "cookiefile": None,
    "cookiesfrombrowser": None,
}
