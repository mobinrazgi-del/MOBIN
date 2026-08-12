"""شناسایی ابزارهای محلی برای صفحه وضعیت سیستم.

فقط خواندنی: این ماژول گزارش می‌دهد چه چیزی نصب است و هرگز خودش چیزی نصب یا
به‌روزرسانی نمی‌کند.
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
from app.services import jsruntime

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
        "detail": "در حال اجرای این برنامه" if ok
                  else "برای این برنامه پایتون ۳٫۱۰ یا بالاتر توصیه می‌شود",
        "required": True,
    }


def _ytdlp_status() -> dict[str, Any]:
    version = None
    source = None
    try:
        import yt_dlp  # noqa: WPS433 - runtime probe
        version = getattr(yt_dlp.version, "__version__", None)
        source = "بسته پایتون (yt_dlp)"
    except Exception:
        pass
    binary = shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")
    if version is None and binary:
        out = _run([binary, "--version"])
        if out:
            version = out.splitlines()[0].strip()
            source = f"فایل اجرایی ({binary})"
    if version is None:
        return {
            "name": "yt-dlp",
            "status": "missing",
            "version": None,
            "path": binary,
            "detail": "برای دریافت هرگونه داده از یوتیوب لازم است. نصب با: pip install -U yt-dlp",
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
        "detail": ("این نسخه yt-dlp بیش از ۴ ماه قدیمی است. یوتیوب زیاد تغییر می‌کند — "
                   "به‌روزرسانی با: pip install -U yt-dlp" if stale
                   else f"موتور دریافت داده آماده است — {source}"),
        "required": True,
    }


def _node_status() -> dict[str, Any]:
    """وضعیت Node به‌عنوان مفسر جاوااسکریپت yt-dlp.

    این مورد برای یوتیوب حیاتی است: بدون مفسر جاوااسکریپت، چالش پخش‌کننده یوتیوب
    حل نمی‌شود. پس وضعیت را از دید خودِ yt-dlp گزارش می‌کنیم، نه صرفاً «نصب است».
    """
    summary = jsruntime.active_summary()
    node = next((r for r in summary["all"] if r["name"] == "node"), None)
    active = summary.get("active")

    if node and node.get("found") and node.get("supported"):
        is_active = active == "node"
        return {
            "name": "Node.js",
            "status": "ready",
            "version": node.get("version"),
            "path": node.get("path"),
            "detail": ("به‌عنوان مفسر جاوااسکریپت فعالِ yt-dlp استفاده می‌شود" if is_active
                       else f"نصب است؛ اما مفسر فعال «{active}» است"),
            "required": True,
        }
    if node and node.get("found") and not node.get("supported"):
        return {
            "name": "Node.js",
            "status": "warning",
            "version": node.get("version"),
            "path": node.get("path"),
            "detail": "نسخه Node قدیمی است. yt-dlp به Node نسخه ۲۲ یا بالاتر نیاز دارد.",
            "required": True,
        }
    if active:
        return {
            "name": "Node.js",
            "status": "warning",
            "version": None,
            "path": None,
            "detail": f"Node نصب نیست، اما مفسر «{active}» در دسترس است و کار می‌کند.",
            "required": False,
        }
    return {
        "name": "Node.js",
        "status": "missing",
        "version": None,
        "path": None,
        "detail": "هیچ مفسر جاوااسکریپتی پیدا نشد. یوتیوب برای پخش‌کننده‌اش چالش "
                  "جاوااسکریپت می‌فرستد و بدون مفسر، دریافت داده ناموفق می‌شود. "
                  "Node.js نسخه ۲۲ یا بالاتر را از nodejs.org نصب کنید.",
        "required": True,
    }


def _js_runtime_status() -> dict[str, Any]:
    """کدام مفسر جاوااسکریپت واقعاً به yt-dlp داده می‌شود."""
    summary = jsruntime.active_summary()
    active = summary.get("active")
    if not active:
        return {
            "name": "مفسر جاوااسکریپت",
            "status": "missing",
            "version": None,
            "path": None,
            "detail": "هیچ مفسری فعال نیست؛ چالش جاوااسکریپت یوتیوب حل نخواهد شد.",
            "required": True,
        }
    forced = " (تعیین‌شده با متغیر محیطی)" if summary.get("forced_by_env") else ""
    return {
        "name": "مفسر جاوااسکریپت",
        "status": "ready",
        "version": summary.get("version"),
        "path": summary.get("path"),
        "detail": f"yt-dlp از «{active}» استفاده می‌کند{forced}",
        "required": True,
    }


def _ffmpeg_status() -> dict[str, Any]:
    binary = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if not binary:
        return {
            "name": "FFmpeg",
            "status": "warning",
            "version": None,
            "path": None,
            "detail": "اختیاری. این برنامه فقط فراداده می‌خواند، پس FFmpeg برای تحلیل لازم نیست.",
            "required": False,
        }
    raw = _run([binary, "-version"]) or ""
    match = re.search(r"ffmpeg version (\S+)", raw)
    return {
        "name": "FFmpeg",
        "status": "ready",
        "version": match.group(1) if match else "نصب‌شده",
        "path": binary,
        "detail": "نصب است (برای تحلیل فرادادهٔ تنها لازم نیست)",
        "required": False,
    }


def _python_package_status(name: str, module: str, label: str,
                           detail_ready: str, detail_missing: str) -> dict[str, Any]:
    """وضعیت یک بسته پایتون که به‌صورت اختیاری در محیط نصب شده است."""
    version = None
    path = None
    try:
        from importlib import metadata
        version = metadata.version(name)
    except Exception:
        pass
    if version is None:
        try:
            mod = __import__(module)
            version = getattr(mod, "__version__", None) or "نصب‌شده"
            path = getattr(mod, "__file__", None)
        except Exception:
            pass
    if version is None:
        binary = shutil.which(name) or shutil.which(name + ".exe")
        if binary:
            out = _run([binary, "--version"])
            version = (out or "نصب‌شده").splitlines()[0].strip() if out else "نصب‌شده"
            path = binary
    if version is None:
        return {"name": label, "status": "warning", "version": None, "path": None,
                "detail": detail_missing, "required": False}
    return {"name": label, "status": "ready", "version": version, "path": path,
            "detail": detail_ready, "required": False}


def _agent_reach_status() -> dict[str, Any]:
    return _python_package_status(
        "agent-reach", "agent_reach", "Agent Reach",
        detail_ready="در محیط محلی نصب است. این برنامه برای دریافت داده مستقیماً از "
                     "yt-dlp استفاده می‌کند و Agent Reach موتور تحلیل نیست.",
        detail_missing="نصب نیست. برای تحلیل یوتیوب لازم نیست — دریافت داده با yt-dlp انجام می‌شود.")


def _mcporter_status() -> dict[str, Any]:
    return _python_package_status(
        "mcporter", "mcporter", "mcporter",
        detail_ready="نصب است (ابزار جانبی محیط؛ در تحلیل یوتیوب استفاده نمی‌شود).",
        detail_missing="نصب نیست. برای تحلیل یوتیوب لازم نیست.")


def collect_status() -> dict[str, Any]:
    # فقط مواردی که واقعاً روی تحلیل یوتیوب اثر دارند در بخش اصلی نمایش داده می‌شوند.
    checks = [_python_status(), _ytdlp_status(), _js_runtime_status(),
              _node_status(), _ffmpeg_status()]
    # ابزارهای محیطی؛ در رابط اصلی نمایش داده نمی‌شوند تا صفحه شلوغ نشود.
    environment = [_agent_reach_status(), _mcporter_status()]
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
        "environment": environment,
        "js_runtime": jsruntime.active_summary(),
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
