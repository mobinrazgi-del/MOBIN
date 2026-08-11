"""Small pure helpers for parsing/normalising values coming out of yt-dlp."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional


def to_int(value: Any) -> Optional[int]:
    """Best-effort int conversion; returns None instead of raising."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        text = value.strip().replace(",", "").replace("\u00a0", "")
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None
    return None


def to_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_upload_date(info: dict[str, Any]) -> tuple[Optional[str], Optional[int]]:
    """Return ``(iso_date, epoch_seconds)`` from a yt-dlp info dict.

    yt-dlp exposes ``upload_date`` as ``YYYYMMDD`` and sometimes ``timestamp``
    or ``release_timestamp``. Either may be missing.
    """
    ts = to_int(info.get("timestamp")) or to_int(info.get("release_timestamp"))
    raw_date = info.get("upload_date") or info.get("release_date")
    iso: Optional[str] = None
    if isinstance(raw_date, str) and len(raw_date) == 8 and raw_date.isdigit():
        try:
            dt = datetime.strptime(raw_date, "%Y%m%d").replace(tzinfo=timezone.utc)
            iso = dt.date().isoformat()
            ts = ts or int(dt.timestamp())
        except ValueError:
            iso = None
    if iso is None and ts:
        iso = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
    return iso, ts


def days_since(timestamp: Optional[int], iso_date: Optional[str] = None) -> Optional[float]:
    """Whole days elapsed since upload (minimum 1 to avoid divide-by-zero)."""
    ts = timestamp
    if ts is None and iso_date:
        try:
            ts = int(datetime.fromisoformat(iso_date).replace(tzinfo=timezone.utc).timestamp())
        except ValueError:
            ts = None
    if ts is None:
        return None
    delta = datetime.now(timezone.utc).timestamp() - ts
    if delta < 0:
        return None
    return max(delta / 86400.0, 1.0)


def best_thumbnail(info: dict[str, Any]) -> Optional[str]:
    """Pick the highest-resolution thumbnail yt-dlp reported."""
    thumb = info.get("thumbnail")
    thumbs = info.get("thumbnails")
    if isinstance(thumbs, list) and thumbs:
        def area(t: dict[str, Any]) -> int:
            w, h = to_int(t.get("width")) or 0, to_int(t.get("height")) or 0
            if w and h:
                return w * h
            return to_int(t.get("preference")) or 0
        ranked = sorted(
            [t for t in thumbs if isinstance(t, dict) and t.get("url")], key=area
        )
        if ranked:
            return ranked[-1].get("url") or thumb
    return thumb


def format_duration(seconds: Optional[float]) -> str:
    if seconds is None:
        return "N/A"
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def safe_div(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    if numerator is None or not denominator:
        return None
    try:
        return numerator / denominator
    except ZeroDivisionError:
        return None
