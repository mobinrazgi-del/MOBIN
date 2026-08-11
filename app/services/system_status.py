"""Local tool detection for the System Status page.

Read-only: this module reports what exists and never installs or upgrades
anything.
"""
from __future__ import annotations

import platform
import re
import shutil
import subprocess
import sys
from typing import Any, Optional

from app.config import APP_VERSION, DB_PATH
from app.database import repository as repo

_TIMEOUT = 12
_CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _run(cmd: list[str]) -> Optional[str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=_TIMEOUT,
                              creationflags=_CREATE_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    out = (proc.stdout or "").strip() or (proc.stderr or "").strip()
    return out or None


def _python_status() -> dict[str, Any]:
    version = platform.python_version()
    major, minor = sys.version_info[:2]
    ok = (major, minor) >= (3, 10)
    return {
        "name": "Python",
        "status": "ready" if ok else "warning",
        "version": version,
        "path": sys.executable,
        "detail": "Running this application" if ok
                  else "Python 3.10+ recommended for this application",
        "required": True,
    }


def _ytdlp_status() -> dict[str, Any]:
    version = None
    source = None
    try:
        import yt_dlp  # noqa: WPS433 - runtime probe
        version = getattr(yt_dlp.version, "__version__", None)
        source = "Python package (yt_dlp)"
    except Exception:
        pass
    binary = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")
    if version is None and binary:
        out = _run([binary, "--version"])
        if out:
            version = out.splitlines()[0].strip()
            source = f"Executable ({binary})"
    if version is None:
        return {
            "name": "yt-dlp",
            "status": "missing",
            "version": None,
            "path": binary,
            "detail": "Required for all YouTube extraction. Install with: pip install -U yt-dlp",
            "required": True,
        }
    stale = False
    match = re.match(r"(\d{4})\.(\d{2})\.(\d{2})", version or "")
    if match:
        from datetime import date
        try:
            released = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            stale = (date.today() - released).days > 120
        except ValueError:
            stale = False
    return {
        "name": "yt-dlp",
        "status": "warning" if stale else "ready",
        "version": version,
        "path": binary or source,
        "detail": ("This yt-dlp build is more than 4 months old. YouTube changes often - "
                   "update with: pip install -U yt-dlp" if stale
                   else f"Extraction engine ready - {source}"),
        "required": True,
    }


def _node_status() -> dict[str, Any]:
    binary = shutil.which("node") or shutil.which("node.exe")
    if not binary:
        return {
            "name": "Node.js",
            "status": "warning",
            "version": None,
            "path": None,
            "detail": "Optional. yt-dlp can use Node as a JavaScript runtime, which "
                      "helps when YouTube ships new player challenges.",
            "required": False,
        }
    version = (_run([binary, "--version"]) or "").strip()
    return {
        "name": "Node.js",
        "status": "ready",
        "version": version,
        "path": binary,
        "detail": "Available as a JavaScript runtime for yt-dlp",
        "required": False,
    }


def _ffmpeg_status() -> dict[str, Any]:
    binary = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if not binary:
        return {
            "name": "FFmpeg",
            "status": "warning",
            "version": None,
            "path": None,
            "detail": "Optional. This app only reads metadata, so FFmpeg is not needed "
                      "for analysis.",
            "required": False,
        }
    raw = _run([binary, "-version"]) or ""
    match = re.search(r"ffmpeg version (\S+)", raw)
    return {
        "name": "FFmpeg",
        "status": "ready",
        "version": match.group(1) if match else "installed",
        "path": binary,
        "detail": "Present (not required for metadata-only analysis)",
        "required": False,
    }


def collect_status() -> dict[str, Any]:
    checks = [_python_status(), _ytdlp_status(), _node_status(), _ffmpeg_status()]
    blocking = [c for c in checks if c["required"] and c["status"] == "missing"]
    if blocking:
        overall = "missing"
    elif any(c["status"] == "warning" for c in checks):
        overall = "warning"
    else:
        overall = "ready"
    try:
        db_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    except OSError:
        db_size = 0
    return {
        "overall": overall,
        "checks": checks,
        "app": {
            "version": APP_VERSION,
            "platform": f"{platform.system()} {platform.release()}",
            "machine": platform.machine(),
            "database_path": str(DB_PATH),
            "database_size_bytes": db_size,
        },
        "database": repo.database_stats(),
        "can_analyze": overall != "missing",
    }
