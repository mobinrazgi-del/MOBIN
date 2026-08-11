"""ساخت مقایسه رقبا و جدول رتبه‌بندی.

کاملاً مبتنی بر شواهد: هر سطر از شاخص‌های ذخیره‌شده ساخته می‌شود و رقیبی که یک
شاخص را ندارد، به‌جای اینکه صفر در نظر گرفته شود، از رتبه‌بندی همان شاخص کنار
گذاشته می‌شود.
"""
from __future__ import annotations

from typing import Any, Optional

from app.database import repository as repo
from app.services.revenue import compute_revenue

# کلید -> (برچسب، بیشتر بهتر است؟، واحد)
LEADERBOARD_METRICS: dict[str, tuple[str, bool, str]] = {
    "subscriber_count": ("مشترکان", True, ""),
    "total_views": ("کل بازدید کانال", True, ""),
    "avg_views": ("میانگین بازدید", True, ""),
    "median_views": ("میانه بازدید", True, ""),
    "max_views": ("بهترین ویدیو", True, ""),
    "avg_views_per_day": ("میانگین بازدید روزانه", True, ""),
    "videos_per_month": ("ویدیو در ماه", True, ""),
    "upload_frequency_days": ("فاصله روزهای انتشار", False, "days"),
    "avg_duration": ("میانگین مدت", True, "s"),
    "shorts_ratio": ("سهم شورتز", True, "%"),
    "engagement_rate": ("نرخ تعامل", True, "%"),
    "like_rate": ("نرخ پسند", True, "%"),
    "views_per_subscriber": ("بازدید به ازای هر مشترک", True, ""),
    "est_monthly_revenue": ("درآمد ماهانه تخمینی", True, "$"),
}


def _competitor_row(summary: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    full = repo.get_competitor(summary["id"]) or summary
    metrics = repo.latest_metrics(summary["id"])
    msum = dict(metrics.get("_summary", {}))
    revenue = compute_revenue(full, msum, settings)
    msum.update(revenue.get("_summary", {}))
    # مقادیر دریافتی سطح کانال بر مقادیر محاسبه‌شده از نمونه اولویت دارند.
    msum["subscriber_count"] = summary.get("subscriber_count")
    msum["total_views"] = summary.get("total_views")
    msum["video_count"] = summary.get("video_count")
    return {
        "id": summary["id"],
        "display_name": summary.get("display_name"),
        "channel_name": summary.get("channel_name"),
        "channel_url": summary.get("channel_url"),
        "avatar_url": summary.get("avatar_url"),
        "handle": summary.get("handle"),
        "last_analyzed_at": summary.get("last_analyzed_at"),
        "custom_rpm": summary.get("custom_rpm"),
        "rpm_used": revenue.get("rpm"),
        "metrics": msum,
        "quality": {k: v.get("quality") for k, v in metrics.items()
                    if isinstance(v, dict) and "quality" in v},
        "video_sample": [
            {"video_id": v.get("video_id"), "title": v.get("title"),
             "view_count": v.get("view_count"), "views_per_day": v.get("views_per_day"),
             "upload_date": v.get("upload_date"), "is_short": bool(v.get("is_short"))}
            for v in repo.get_videos(summary["id"])
        ],
    }


def build_comparison(competitor_ids: list[int]) -> dict[str, Any]:
    settings = repo.get_settings()
    all_competitors = {c["id"]: c for c in repo.list_competitors()}
    rows = [_competitor_row(all_competitors[cid], settings)
            for cid in competitor_ids if cid in all_competitors]

    # بهترین مقدار هر شاخص (فقط میان رقبایی که واقعاً آن را دارند).
    best: dict[str, Any] = {}
    for key, (label, higher, unit) in LEADERBOARD_METRICS.items():
        candidates = [(r["id"], r["metrics"].get(key)) for r in rows
                      if isinstance(r["metrics"].get(key), (int, float))]
        if not candidates:
            continue
        winner = (max if higher else min)(candidates, key=lambda x: x[1])
        best[key] = {"competitor_id": winner[0], "value": winner[1],
                     "label": label, "unit": unit, "higher_is_better": higher}

    return {
        "competitors": rows,
        "best": best,
        "metric_definitions": {
            k: {"label": v[0], "higher_is_better": v[1], "unit": v[2]}
            for k, v in LEADERBOARD_METRICS.items()
        },
        "revenue_mode": bool(settings.get("revenue_mode")),
        "currency": settings.get("currency_code", "USD"),
    }


def build_leaderboard(sort_key: str = "avg_views",
                      competitor_ids: Optional[list[int]] = None) -> dict[str, Any]:
    settings = repo.get_settings()
    competitors = repo.list_competitors()
    if competitor_ids:
        wanted = set(competitor_ids)
        competitors = [c for c in competitors if c["id"] in wanted]
    rows = [_competitor_row(c, settings) for c in competitors]

    if sort_key not in LEADERBOARD_METRICS:
        sort_key = "avg_views"
    higher = LEADERBOARD_METRICS[sort_key][1]
    ranked = sorted(
        rows,
        key=lambda r: (r["metrics"].get(sort_key) is None,
                       -(r["metrics"].get(sort_key) or 0) if higher
                       else (r["metrics"].get(sort_key) or 0)),
    )
    for index, row in enumerate(ranked, start=1):
        row["rank"] = index if row["metrics"].get(sort_key) is not None else None

    leaders: dict[str, Any] = {}
    for key, (label, hib, unit) in LEADERBOARD_METRICS.items():
        candidates = [r for r in rows if isinstance(r["metrics"].get(key), (int, float))]
        if not candidates:
            continue
        winner = (max if hib else min)(candidates, key=lambda r: r["metrics"][key])
        leaders[key] = {
            "label": label, "unit": unit,
            "competitor_id": winner["id"],
            "display_name": winner["display_name"],
            "value": winner["metrics"][key],
        }

    return {
        "rows": ranked,
        "leaders": leaders,
        "sort_key": sort_key,
        "metric_definitions": {
            k: {"label": v[0], "higher_is_better": v[1], "unit": v[2]}
            for k, v in LEADERBOARD_METRICS.items()
        },
        "revenue_mode": bool(settings.get("revenue_mode")),
        "currency": settings.get("currency_code", "USD"),
        "note": "هر شاخص جداگانه رتبه‌بندی می‌شود. رقیبی که یک شاخص را ندارد در انتهای "
                "همان شاخص می‌آید و صفر در نظر گرفته نمی‌شود.",
    }
