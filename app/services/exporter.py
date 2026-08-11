"""خروجی گرفتن به شکل CSV و JSON.

خروجی JSON کل ساختار را نگه می‌دارد (فیلدهای خام دریافتی + شاخص‌های محاسبه‌شده +
منشأ داده) تا بتوان فایل را برای تحلیل عمیق‌تر به ابزار دیگری داد. خروجی CSV
عمداً ساده و خوانا برای انسان است و با کدگذاری utf-8-sig نوشته می‌شود تا اکسل
متن فارسی را درست باز کند.
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import APP_NAME, APP_VERSION, EXPORT_DIR
from app.database import repository as repo
from app.services.analyzer import build_competitor_view
from app.services.revenue import compute_revenue
from app.utils.formatting import format_duration

_NA = "نامشخص"


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def _safe(value: Any) -> Any:
    return _NA if value is None or value == "" else value


def _slug(text: str) -> str:
    keep = [c if c.isalnum() or c in "-_" else "-" for c in (text or "export")]
    return "".join(keep).strip("-").lower()[:60] or "export"


# ---------------------------------------------------------------------------
# جی‌سون
# ---------------------------------------------------------------------------

def build_json_payload(competitor_ids: Optional[list[int]] = None) -> dict[str, Any]:
    settings = repo.get_settings()
    competitors = repo.list_competitors()
    if competitor_ids:
        wanted = set(competitor_ids)
        competitors = [c for c in competitors if c["id"] in wanted]

    payload: dict[str, Any] = {
        "export_format": "yca.v1",
        "generated_by": f"{APP_NAME} {APP_VERSION}",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "notes": {
            "quality_states": {
                "collected": "مقدار مستقیماً از یوتیوب و از طریق yt-dlp گرفته شده",
                "calculated": "مقدار توسط این برنامه از داده‌های جمع‌آوری‌شده محاسبه شده",
                "estimated": "برآورد بر پایه فرض‌های واردشده توسط کاربر (مثل RPM)",
                "unavailable": "قابل دریافت نبود — «نامشخص» نمایش داده می‌شود، هرگز حدس زده نمی‌شود",
            },
            "disclaimer": "مقادیر محاسبه‌شده و تخمینی توسط این ابزار تولید شده‌اند "
                          "و آمار رسمی یوتیوب نیستند.",
        },
        "settings": {
            "max_videos": settings.get("max_videos"),
            "deep_fetch": settings.get("deep_fetch"),
            "revenue_mode": settings.get("revenue_mode"),
            "global_rpm": settings.get("global_rpm"),
            "currency_code": settings.get("currency_code"),
            "currency_rate": settings.get("currency_rate"),
        },
        "competitors": [],
    }

    for summary in competitors:
        view = build_competitor_view(summary["id"])
        if not view:
            continue
        competitor = view["competitor"]
        metrics = view["metrics"]
        revenue = compute_revenue(competitor, metrics.get("_summary", {}), settings)
        payload["competitors"].append({
            "id": competitor["id"],
            "display_name": competitor.get("display_name"),
            "channel": {
                "channel_id": competitor.get("channel_id"),
                "channel_name": competitor.get("channel_name"),
                "channel_url": competitor.get("channel_url"),
                "handle": competitor.get("handle"),
                "description": competitor.get("description"),
                "avatar_url": competitor.get("avatar_url"),
                "subscriber_count": competitor.get("subscriber_count"),
                "total_views": competitor.get("total_views"),
                "video_count": competitor.get("video_count"),
                "country": competitor.get("country"),
                "is_verified": competitor.get("is_verified"),
                "created_date": competitor.get("created_date"),
                "first_analyzed_at": competitor.get("first_analyzed_at"),
                "last_analyzed_at": competitor.get("last_analyzed_at"),
            },
            "metrics": {k: v for k, v in metrics.items() if not k.startswith("_")},
            "metrics_summary": metrics.get("_summary", {}),
            "title_patterns": metrics.get("_titles", {}),
            "revenue_estimate": revenue,
            "videos": [
                {
                    "video_id": v.get("video_id"),
                    "title": v.get("title"),
                    "url": v.get("url"),
                    "upload_date": v.get("upload_date"),
                    "duration_seconds": v.get("duration"),
                    "view_count": v.get("view_count"),
                    "like_count": v.get("like_count"),
                    "comment_count": v.get("comment_count"),
                    "views_per_day": v.get("views_per_day"),
                    "is_short": bool(v.get("is_short")),
                    "live_status": v.get("live_status"),
                    "thumbnail_url": v.get("thumbnail_url"),
                    "tags": v.get("tags"),
                    "categories": v.get("categories"),
                    "description": v.get("description"),
                    "data_completeness": v.get("detail_level"),
                }
                for v in view["videos"]
            ],
        })
    return payload


def export_json(competitor_ids: Optional[list[int]] = None) -> tuple[str, str]:
    payload = build_json_payload(competitor_ids)
    if competitor_ids and len(competitor_ids) == 1 and payload["competitors"]:
        name = _slug(payload["competitors"][0]["display_name"])
    else:
        name = "all-competitors"
    filename = f"yca-{name}-{_stamp()}.json"
    path = EXPORT_DIR / filename
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path), filename


# ---------------------------------------------------------------------------
# سی‌اس‌وی
# ---------------------------------------------------------------------------

_VIDEO_COLUMNS = [
    "رقیب", "نام کانال", "عنوان ویدیو", "نشانی ویدیو", "شناسه ویدیو",
    "تاریخ انتشار", "مدت", "مدت (ثانیه)", "بازدید", "پسند", "دیدگاه",
    "بازدید روزانه", "نرخ پسند (٪)", "نرخ دیدگاه (٪)", "نوع", "وضعیت پخش زنده",
    "کامل بودن داده", "نشانی بندانگشتی", "برچسب‌ها",
]


def build_videos_csv(competitor_ids: Optional[list[int]] = None) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(_VIDEO_COLUMNS)
    competitors = repo.list_competitors()
    if competitor_ids:
        wanted = set(competitor_ids)
        competitors = [c for c in competitors if c["id"] in wanted]
    for summary in competitors:
        videos = repo.get_videos(summary["id"])
        for v in videos:
            views = v.get("view_count")
            likes = v.get("like_count")
            comments = v.get("comment_count")
            like_rate = round(likes / views * 100, 4) if likes is not None and views else None
            comment_rate = (round(comments / views * 100, 4)
                            if comments is not None and views else None)
            writer.writerow([
                summary.get("display_name"),
                _safe(v.get("channel_name")),
                _safe(v.get("title")),
                _safe(v.get("url")),
                _safe(v.get("video_id")),
                _safe(v.get("upload_date")),
                format_duration(v.get("duration")),
                _safe(v.get("duration")),
                _safe(views), _safe(likes), _safe(comments),
                _safe(v.get("views_per_day")),
                _safe(like_rate), _safe(comment_rate),
                "شورتز" if v.get("is_short") else "ویدیوی بلند",
                _safe(v.get("live_status")),
                _safe(v.get("detail_level")),
                _safe(v.get("thumbnail_url")),
                "; ".join(v.get("tags") or []) or _NA,
            ])
    return buf.getvalue()


_SUMMARY_COLUMNS = [
    "رقیب", "نام کانال", "نشانی کانال", "شناسه کانال", "کشور",
    "مشترکان (دریافتی)", "کل بازدید (دریافتی)", "کل ویدیوها (دریافتی)",
    "ویدیوهای تحلیل‌شده", "میانگین بازدید (محاسبه‌شده)", "میانه بازدید (محاسبه‌شده)",
    "بیشترین بازدید (محاسبه‌شده)", "کمترین بازدید (محاسبه‌شده)",
    "میانگین بازدید روزانه (محاسبه‌شده)", "ویدیو در ماه (محاسبه‌شده)",
    "فاصله روزهای انتشار (محاسبه‌شده)", "میانگین مدت به ثانیه (محاسبه‌شده)",
    "سهم شورتز ٪ (محاسبه‌شده)", "نرخ پسند ٪ (محاسبه‌شده)", "نرخ دیدگاه ٪ (محاسبه‌شده)",
    "نرخ تعامل ٪ (محاسبه‌شده)", "بازدید به ازای مشترک (محاسبه‌شده)",
    "روند (محاسبه‌شده)", "بازدید ماهانه تخمینی", "درآمد ماهانه تخمینی",
    "واحد پول", "RPM استفاده‌شده", "آخرین تحلیل",
]


def build_summary_csv(competitor_ids: Optional[list[int]] = None) -> str:
    settings = repo.get_settings()
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(_SUMMARY_COLUMNS)
    competitors = repo.list_competitors()
    if competitor_ids:
        wanted = set(competitor_ids)
        competitors = [c for c in competitors if c["id"] in wanted]
    for summary in competitors:
        full = repo.get_competitor(summary["id"]) or summary
        metrics = repo.latest_metrics(summary["id"]).get("_summary", {})
        revenue = compute_revenue(full, metrics, settings).get("_summary", {})
        writer.writerow([
            summary.get("display_name"),
            _safe(summary.get("channel_name")),
            _safe(summary.get("channel_url")),
            _safe(summary.get("channel_id")),
            _safe(summary.get("country")),
            _safe(summary.get("subscriber_count")),
            _safe(summary.get("total_views")),
            _safe(summary.get("video_count")),
            _safe(metrics.get("sample_size")),
            _safe(metrics.get("avg_views")),
            _safe(metrics.get("median_views")),
            _safe(metrics.get("max_views")),
            _safe(metrics.get("min_views")),
            _safe(metrics.get("avg_views_per_day")),
            _safe(metrics.get("videos_per_month")),
            _safe(metrics.get("upload_frequency_days")),
            _safe(metrics.get("avg_duration")),
            _safe(metrics.get("shorts_ratio")),
            _safe(metrics.get("like_rate")),
            _safe(metrics.get("comment_rate")),
            _safe(metrics.get("engagement_rate")),
            _safe(metrics.get("views_per_subscriber")),
            _safe(metrics.get("trend")),
            _safe(revenue.get("est_monthly_views")),
            _safe(revenue.get("est_monthly_revenue")),
            settings.get("currency_code", "USD"),
            _safe(settings.get("global_rpm")),
            _safe(summary.get("last_analyzed_at")),
        ])
    return buf.getvalue()


def export_csv(kind: str = "videos",
               competitor_ids: Optional[list[int]] = None) -> tuple[str, str]:
    content = build_summary_csv(competitor_ids) if kind == "summary" \
        else build_videos_csv(competitor_ids)
    filename = f"yca-{kind}-{_stamp()}.csv"
    path = EXPORT_DIR / filename
    # utf-8-sig تا اکسل ویندوز متن فارسی را درست باز کند.
    path.write_text(content, encoding="utf-8-sig")
    return str(path), filename


def list_exports(limit: int = 30) -> list[dict[str, Any]]:
    files = []
    for p in sorted(EXPORT_DIR.glob("yca-*"), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            stat = p.stat()
        except OSError:
            continue
        files.append({
            "name": p.name,
            "size_bytes": stat.st_size,
            "modified": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
                        .isoformat(timespec="seconds"),
            "kind": "json" if p.suffix == ".json" else "csv",
        })
    return files[:limit]
