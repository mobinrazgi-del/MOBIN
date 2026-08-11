"""لایه دسترسی به داده: هر چیزی که از SQLite می‌خواند یا در آن می‌نویسد اینجاست."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import DEFAULT_SETTINGS
from app.database.db import get_conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dumps(value: Any) -> Optional[str]:
    if value is None:
        return None
    return json.dumps(value, ensure_ascii=False, default=str)


def _loads(value: Optional[str], default: Any = None) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return default


def row_to_dict(row) -> dict[str, Any]:
    return {k: row[k] for k in row.keys()} if row is not None else {}


# ---------------------------------------------------------------------------
# تنظیمات
# ---------------------------------------------------------------------------

def get_settings() -> dict[str, Any]:
    """ترکیب مقادیر پیش‌فرض با تغییرات کاربر، با حفظ نوع اصلی داده‌ها."""
    settings = dict(DEFAULT_SETTINGS)
    with get_conn() as conn:
        for row in conn.execute("SELECT key, value FROM settings"):
            settings[row["key"]] = _loads(row["value"], row["value"])
    return settings


def update_settings(updates: dict[str, Any]) -> dict[str, Any]:
    allowed = set(DEFAULT_SETTINGS)
    with get_conn() as conn:
        for key, value in updates.items():
            if key not in allowed:
                continue
            conn.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, _dumps(value)),
            )
    return get_settings()


# ---------------------------------------------------------------------------
# رقبا
# ---------------------------------------------------------------------------

def upsert_competitor(channel: dict[str, Any], source_url: str) -> int:
    """درج یا به‌روزرسانی یک رقیب بر پایه channel_id. شناسه سطر را برمی‌گرداند."""
    now = _now()
    channel_id = channel.get("channel_id")
    name = channel.get("channel_name") or channel.get("handle") or "کانال نامشخص"
    payload = (
        channel_id,
        name,
        channel.get("channel_url"),
        channel.get("handle"),
        channel.get("description"),
        channel.get("avatar_url"),
        channel.get("banner_url"),
        channel.get("subscriber_count"),
        channel.get("total_views"),
        channel.get("video_count"),
        channel.get("created_date"),
        channel.get("country"),
        channel.get("is_verified"),
        source_url,
        now,
        _dumps(channel),
    )
    with get_conn() as conn:
        existing = None
        if channel_id:
            existing = conn.execute(
                "SELECT id FROM competitors WHERE channel_id = ?", (channel_id,)
            ).fetchone()
        if existing:
            conn.execute(
                """UPDATE competitors SET
                       channel_name=?, channel_url=?, handle=?, description=?,
                       avatar_url=?, banner_url=?, subscriber_count=?, total_views=?,
                       video_count=?, created_date=?, country=?, is_verified=?,
                       source_url=?, last_analyzed_at=?, raw_json=?
                   WHERE id=?""",
                payload[1:] + (existing["id"],),
            )
            return int(existing["id"])
        cur = conn.execute(
            """INSERT INTO competitors
                   (channel_id, display_name, channel_name, channel_url, handle,
                    description, avatar_url, banner_url, subscriber_count, total_views,
                    video_count, created_date, country, is_verified, source_url,
                    first_analyzed_at, last_analyzed_at, raw_json)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (channel_id, name) + payload[1:-2] + (now, now, payload[-1]),
        )
        return int(cur.lastrowid)


def list_competitors() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT c.*,
                      (SELECT COUNT(*) FROM videos v WHERE v.competitor_id = c.id)
                          AS stored_videos
               FROM competitors c
               ORDER BY c.last_analyzed_at DESC"""
        ).fetchall()
    out = []
    for row in rows:
        item = row_to_dict(row)
        item.pop("raw_json", None)
        item["metrics"] = latest_metrics(item["id"])
        out.append(item)
    return out


def get_competitor(competitor_id: int) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM competitors WHERE id = ?", (competitor_id,)
        ).fetchone()
    if row is None:
        return None
    item = row_to_dict(row)
    item["raw"] = _loads(item.pop("raw_json", None), {})
    return item


def rename_competitor(competitor_id: int, display_name: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE competitors SET display_name = ? WHERE id = ?",
            (display_name.strip(), competitor_id),
        )
        return cur.rowcount > 0


def set_custom_rpm(competitor_id: int, rpm: Optional[float]) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE competitors SET custom_rpm = ? WHERE id = ?", (rpm, competitor_id)
        )
        return cur.rowcount > 0


def delete_competitor(competitor_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM competitors WHERE id = ?", (competitor_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# ویدیوها
# ---------------------------------------------------------------------------

def replace_videos(competitor_id: int, videos: list[dict[str, Any]]) -> int:
    """جایگزینی مجموعه ویدیوهای ذخیره‌شده یک رقیب (تحلیل مجدد نتیجه را تکرار نمی‌کند)."""
    now = _now()
    with get_conn() as conn:
        conn.execute("DELETE FROM videos WHERE competitor_id = ?", (competitor_id,))
        rows = [
            (
                competitor_id,
                v.get("video_id"),
                v.get("title"),
                v.get("url"),
                v.get("upload_date"),
                v.get("timestamp"),
                v.get("duration"),
                v.get("view_count"),
                v.get("like_count"),
                v.get("comment_count"),
                v.get("thumbnail_url"),
                v.get("channel_name"),
                v.get("channel_id"),
                v.get("description"),
                _dumps(v.get("tags")),
                _dumps(v.get("categories")),
                1 if v.get("is_short") else 0,
                v.get("live_status"),
                v.get("availability"),
                v.get("views_per_day"),
                now,
                v.get("detail_level", "flat"),
                _dumps(v),
            )
            for v in videos
            if v.get("video_id")
        ]
        conn.executemany(
            """INSERT OR REPLACE INTO videos
                 (competitor_id, video_id, title, url, upload_date, timestamp, duration,
                  view_count, like_count, comment_count, thumbnail_url, channel_name,
                  channel_id, description, tags_json, categories_json, is_short,
                  live_status, availability, views_per_day, fetched_at, detail_level, raw_json)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            rows,
        )
        return len(rows)


def get_videos(competitor_id: int) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM videos WHERE competitor_id = ? ORDER BY COALESCE(timestamp,0) DESC",
            (competitor_id,),
        ).fetchall()
    videos = []
    for row in rows:
        item = row_to_dict(row)
        item["tags"] = _loads(item.pop("tags_json", None), [])
        item["categories"] = _loads(item.pop("categories_json", None), [])
        item["raw"] = _loads(item.pop("raw_json", None), {})
        item["is_short"] = bool(item.get("is_short"))
        videos.append(item)
    return videos


def get_video(competitor_id: int, video_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM videos WHERE competitor_id = ? AND video_id = ?",
            (competitor_id, video_id),
        ).fetchone()
    if row is None:
        return None
    item = row_to_dict(row)
    item["tags"] = _loads(item.pop("tags_json", None), [])
    item["categories"] = _loads(item.pop("categories_json", None), [])
    item["raw"] = _loads(item.pop("raw_json", None), {})
    item["is_short"] = bool(item.get("is_short"))
    return item


def find_video_anywhere(video_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM videos WHERE video_id = ? ORDER BY fetched_at DESC LIMIT 1",
            (video_id,),
        ).fetchone()
    if row is None:
        return None
    item = row_to_dict(row)
    item["tags"] = _loads(item.pop("tags_json", None), [])
    item["categories"] = _loads(item.pop("categories_json", None), [])
    item["raw"] = _loads(item.pop("raw_json", None), {})
    item["is_short"] = bool(item.get("is_short"))
    return item


# ---------------------------------------------------------------------------
# عکس‌های لحظه‌ای شاخص‌ها
# ---------------------------------------------------------------------------

def save_metrics(competitor_id: int, metrics: dict[str, Any]) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO metrics_snapshots(competitor_id, created_at, metrics_json) VALUES (?,?,?)",
            (competitor_id, _now(), _dumps(metrics)),
        )
        # فقط ۲۰ عکس لحظه‌ای اخیر برای هر رقیب نگه داشته می‌شود
        conn.execute(
            """DELETE FROM metrics_snapshots
               WHERE competitor_id = ? AND id NOT IN (
                   SELECT id FROM metrics_snapshots WHERE competitor_id = ?
                   ORDER BY id DESC LIMIT 20)""",
            (competitor_id, competitor_id),
        )


def latest_metrics(competitor_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT metrics_json FROM metrics_snapshots WHERE competitor_id = ? "
            "ORDER BY id DESC LIMIT 1",
            (competitor_id,),
        ).fetchone()
    return _loads(row["metrics_json"], {}) if row else {}


# ---------------------------------------------------------------------------
# ویدیوهای تحلیل‌شده مستقل
# ---------------------------------------------------------------------------

def save_analyzed_video(video: dict[str, Any], competitor_id: Optional[int]) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO analyzed_videos(video_id, competitor_id, title, url, analyzed_at, raw_json)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(video_id) DO UPDATE SET
                   competitor_id=excluded.competitor_id, title=excluded.title,
                   url=excluded.url, analyzed_at=excluded.analyzed_at,
                   raw_json=excluded.raw_json""",
            (
                video.get("video_id"),
                competitor_id,
                video.get("title"),
                video.get("url"),
                _now(),
                _dumps(video),
            ),
        )


def get_analyzed_video(video_id: str) -> Optional[dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM analyzed_videos WHERE video_id = ?", (video_id,)
        ).fetchone()
    if row is None:
        return None
    item = row_to_dict(row)
    item["raw"] = _loads(item.pop("raw_json", None), {})
    return item


def list_analyzed_videos(limit: int = 50) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT video_id, competitor_id, title, url, analyzed_at FROM analyzed_videos "
            "ORDER BY analyzed_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [row_to_dict(r) for r in rows]


# ---------------------------------------------------------------------------
# گزارش دریافت داده
# ---------------------------------------------------------------------------

def log_extraction(url: str, kind: str, status: str, message: str, technical: str = "") -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO extraction_log(created_at, url, kind, status, message, technical) "
            "VALUES (?,?,?,?,?,?)",
            (_now(), url, kind, status, message, technical[:4000]),
        )
        conn.execute(
            "DELETE FROM extraction_log WHERE id NOT IN "
            "(SELECT id FROM extraction_log ORDER BY id DESC LIMIT 200)"
        )


def recent_logs(limit: int = 25) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM extraction_log ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [row_to_dict(r) for r in rows]


def database_stats() -> dict[str, Any]:
    with get_conn() as conn:
        competitors = conn.execute("SELECT COUNT(*) c FROM competitors").fetchone()["c"]
        videos = conn.execute("SELECT COUNT(*) c FROM videos").fetchone()["c"]
        analyses = conn.execute("SELECT COUNT(*) c FROM analyzed_videos").fetchone()["c"]
    return {"competitors": competitors, "videos": videos, "video_analyses": analyses}
