"""شناسایی و پیکربندی مفسر جاوااسکریپت برای yt-dlp.

یوتیوب برای ساخت امضای پخش‌کننده، «چالش جاوااسکریپت» می‌فرستد. ابزار yt-dlp برای
حل آن به یک مفسر جاوااسکریپت نیاز دارد و اگر مفسری در دسترس نباشد، دریافت داده
با خطا یا با داده ناقص برمی‌گردد.

نکته مهم: مفسر پیش‌فرض yt-dlp «deno» است، نه Node. اگر روی این رایانه فقط Node
نصب باشد و ما چیزی تعیین نکنیم، yt-dlp سراغ deno می‌رود، آن را پیدا نمی‌کند و
چالش جاوااسکریپت حل نمی‌شود. این ماژول همان حلقه گمشده را پر می‌کند: مفسرهای
واقعاً نصب‌شده را پیدا می‌کند و آن‌ها را هم به API پایتونی و هم به خط فرمان
yt-dlp می‌دهد.

این ماژول فقط «پیکربندی» است — هیچ دریافت داده‌ای انجام نمی‌دهد و لایه استخراج را
از لایه تحلیل جدا نگه می‌دارد.
"""
from __future__ import annotations

import logging
import os
import shutil
from typing import Any, Optional

log = logging.getLogger(__name__)

# ترتیب اولویت همان ترتیب خود yt-dlp است (از بالاترین به پایین‌ترین).
# هر مورد: (نام رسمی در yt-dlp، نام فایل اجرایی، کمینه نسخه پشتیبانی‌شده)
RUNTIME_ORDER: tuple[tuple[str, str], ...] = (
    ("deno", "deno"),
    ("node", "node"),
    ("bun", "bun"),
    ("quickjs", "qjs"),
)

# اگر کاربر بخواهد دستی تعیین کند:  set YCA_JS_RUNTIME=node
_ENV_RUNTIME = "YCA_JS_RUNTIME"
_ENV_RUNTIME_PATH = "YCA_JS_RUNTIME_PATH"


def _which(basename: str) -> Optional[str]:
    return shutil.which(basename) or shutil.which(basename + ".exe")


def probe_runtime(name: str, path: Optional[str] = None) -> dict[str, Any]:
    """یک مفسر مشخص را بررسی می‌کند و نسخه و پشتیبانی‌شدن آن را برمی‌گرداند.

    از خود کلاس‌های yt-dlp استفاده می‌کند تا نتیجه دقیقاً همانی باشد که yt-dlp
    هنگام دریافت داده می‌بیند (از جمله بررسی کمینه نسخه).
    """
    result: dict[str, Any] = {
        "name": name, "found": False, "path": path,
        "version": None, "supported": False, "error": None,
    }
    try:
        from yt_dlp.globals import supported_js_runtimes
    except Exception as exc:  # pragma: no cover - نسخه قدیمی yt-dlp
        result["error"] = f"نسخه yt-dlp از تعیین مفسر جاوااسکریپت پشتیبانی نمی‌کند ({exc})"
        return result

    runtime_cls = supported_js_runtimes.value.get(name)
    if runtime_cls is None:
        result["error"] = "این مفسر در نسخه فعلی yt-dlp پشتیبانی نمی‌شود"
        return result
    try:
        info = runtime_cls(path=path).info
    except Exception as exc:  # pragma: no cover - دفاعی
        result["error"] = str(exc)[:200]
        return result
    if info is None:
        return result
    result.update({
        "found": True,
        "path": getattr(info, "path", path),
        "version": getattr(info, "version", None),
        "supported": bool(getattr(info, "supported", False)),
    })
    if result["found"] and not result["supported"]:
        result["error"] = "نسخه نصب‌شده قدیمی‌تر از کمینه موردنیاز yt-dlp است"
    return result


def detect_runtimes() -> list[dict[str, Any]]:
    """همه مفسرهای شناخته‌شده را بررسی می‌کند (برای صفحه وضعیت سیستم)."""
    found: list[dict[str, Any]] = []
    for name, basename in RUNTIME_ORDER:
        binary = _which(basename)
        info = probe_runtime(name, binary)
        info["binary_on_path"] = binary
        found.append(info)
    return found


def _forced_runtime() -> Optional[tuple[str, Optional[str]]]:
    """مفسری که کاربر با متغیر محیطی تحمیل کرده است."""
    name = (os.environ.get(_ENV_RUNTIME) or "").strip().lower()
    if not name:
        return None
    valid = {n for n, _ in RUNTIME_ORDER}
    if name not in valid:
        log.warning("مقدار %s=%r معتبر نیست؛ نادیده گرفته شد. مقادیر مجاز: %s",
                    _ENV_RUNTIME, name, ", ".join(sorted(valid)))
        return None
    return name, (os.environ.get(_ENV_RUNTIME_PATH) or "").strip() or None


def select_runtimes() -> list[dict[str, Any]]:
    """مفسرهای قابل استفاده را به ترتیب اولویت برمی‌گرداند.

    فقط مفسرهایی که واقعاً نصب و نسخه‌شان پشتیبانی می‌شود انتخاب می‌شوند، پس
    yt-dlp وقت خود را برای مفسری که وجود ندارد تلف نمی‌کند.
    """
    forced = _forced_runtime()
    if forced:
        name, path = forced
        info = probe_runtime(name, path or _which(dict(RUNTIME_ORDER)[name]))
        if info["found"]:
            return [info]
        log.warning("مفسر تحمیلی %r پیدا نشد؛ به شناسایی خودکار برگشتیم.", name)

    usable: list[dict[str, Any]] = []
    for name, basename in RUNTIME_ORDER:
        binary = _which(basename)
        if not binary:
            continue
        info = probe_runtime(name, binary)
        if info["found"] and info["supported"]:
            usable.append(info)
    return usable


def ytdlp_python_opts() -> dict[str, Any]:
    """گزینه‌های مربوط به مفسر جاوااسکریپت برای ``yt_dlp.YoutubeDL(...)``.

    قالب موردانتظار yt-dlp این است:  ``{'node': {'path': 'C:\\...\\node.exe'}}``
    اگر هیچ مفسری پیدا نشود، دیکشنری خالی برمی‌گردد تا رفتار پیش‌فرض yt-dlp
    دست‌نخورده بماند.
    """
    runtimes = select_runtimes()
    if not runtimes:
        return {}
    mapping: dict[str, dict[str, Any]] = {}
    for info in runtimes:
        config: dict[str, Any] = {}
        if info.get("path"):
            config["path"] = info["path"]
        mapping[info["name"]] = config
    return {"js_runtimes": mapping}


def ytdlp_cli_args() -> list[str]:
    """همان پیکربندی، اما به شکل آرگومان‌های خط فرمان yt-dlp.

    خروجی نمونه:  ``['--js-runtimes', 'node:C:\\Program Files\\nodejs\\node.exe']``
    """
    args: list[str] = []
    for info in select_runtimes():
        value = info["name"]
        if info.get("path"):
            value = f"{value}:{info['path']}"
        args += ["--js-runtimes", value]
    return args


def active_summary() -> dict[str, Any]:
    """خلاصه‌ای خوانا از وضعیت مفسر، برای نمایش در صفحه وضعیت سیستم."""
    runtimes = select_runtimes()
    primary = runtimes[0] if runtimes else None
    return {
        "active": primary["name"] if primary else None,
        "path": primary.get("path") if primary else None,
        "version": primary.get("version") if primary else None,
        "enabled": [r["name"] for r in runtimes],
        "forced_by_env": bool(_forced_runtime()),
        "all": detect_runtimes(),
    }
