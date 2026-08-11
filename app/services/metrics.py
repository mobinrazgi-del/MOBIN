"""محاسبات قطعی شاخص‌ها.

هر تابع اینجا فقط روی داده‌ای کار می‌کند که واقعاً دریافت شده است. وقتی
ورودی‌ها موجود نباشند نتیجه ``None`` است که رابط کاربری آن را «نامشخص» نشان
می‌دهد. هیچ چیزی در این ماژول با شبکه ارتباط نمی‌گیرد یا مقداری را حدس نمی‌زند.
"""
from __future__ import annotations

import statistics
from datetime import datetime, timezone
from typing import Any, Optional

from app.models.schemas import Metric, calculated, collected, unavailable
from app.utils.formatting import days_since, safe_div, to_int


def _views(videos: list[dict[str, Any]]) -> list[int]:
    return [v["view_count"] for v in videos if to_int(v.get("view_count")) is not None]


def _span_days(videos: list[dict[str, Any]]) -> Optional[float]:
    """تعداد روز میان قدیمی‌ترین و جدیدترین انتشار در نمونه."""
    stamps = [v["timestamp"] for v in videos if v.get("timestamp")]
    if len(stamps) < 2:
        return None
    return max((max(stamps) - min(stamps)) / 86400.0, 1.0)


def compute_channel_metrics(channel: dict[str, Any],
                            videos: list[dict[str, Any]]) -> dict[str, Any]:
    """محاسبه مجموعه کامل شاخص‌های کانال.

    یک دیکشنری ``{کلید: Metric.to_dict()}`` به‌همراه بخش ``_summary`` شامل
    اعداد ساده برمی‌گرداند که نمودارها، مرتب‌سازی و خروجی‌ها از آن استفاده می‌کنند.
    """
    metrics: dict[str, Metric] = {}
    non_live = [v for v in videos
                if (v.get("live_status") or "not_live") in {"not_live", "was_live", None}]
    sample = non_live or videos
    views = _views(sample)
    durations = [v["duration"] for v in sample if to_int(v.get("duration")) is not None]
    likes = [v["like_count"] for v in sample if to_int(v.get("like_count")) is not None]
    comments = [v["comment_count"] for v in sample if to_int(v.get("comment_count")) is not None]
    vpds = [v["views_per_day"] for v in sample if v.get("views_per_day") is not None]

    # --- اطلاعات دریافتی سطح کانال ---------------------------------------
    metrics["subscriber_count"] = collected(
        "subscriber_count", "مشترکان", channel.get("subscriber_count"))
    metrics["total_views"] = collected(
        "total_views", "کل بازدید کانال", channel.get("total_views"))
    metrics["video_count"] = collected(
        "video_count", "تعداد کل ویدیوها", channel.get("video_count"))
    metrics["country"] = collected("country", "کشور", channel.get("country"))
    metrics["created_date"] = Metric(
        "created_date", "تاریخ ساخت کانال", channel.get("created_date"),
        note="yt-dlp تاریخ ساخت کانال را ارائه نمی‌دهد")

    metrics["sample_size"] = calculated(
        "sample_size", "ویدیوهای تحلیل‌شده", len(videos),
        note="ویدیوهای اخیر جمع‌آوری‌شده برای این تحلیل")

    # --- توزیع بازدید -----------------------------------------------------
    if views:
        metrics["avg_views"] = calculated("avg_views", "میانگین بازدید",
                                          round(statistics.fmean(views), 1))
        metrics["median_views"] = calculated("median_views", "میانه بازدید",
                                             round(statistics.median(views), 1))
        metrics["max_views"] = calculated("max_views", "بیشترین بازدید", max(views))
        metrics["min_views"] = calculated("min_views", "کمترین بازدید", min(views))
        metrics["total_sample_views"] = calculated(
            "total_sample_views", "بازدید نمونه", sum(views))
        if len(views) > 1:
            metrics["views_stdev"] = calculated(
                "views_stdev", "پراکندگی بازدید (انحراف معیار)", round(statistics.stdev(views), 1))
    else:
        for key, label in [("avg_views", "میانگین بازدید"), ("median_views", "میانه بازدید"),
                           ("max_views", "بیشترین بازدید"), ("min_views", "کمترین بازدید")]:
            metrics[key] = unavailable(key, label, "هیچ آمار بازدیدی موجود نیست")

    # --- مدت ویدیو --------------------------------------------------------
    if durations:
        metrics["avg_duration"] = calculated(
            "avg_duration", "میانگین مدت", round(statistics.fmean(durations), 1), "s")
        metrics["median_duration"] = calculated(
            "median_duration", "میانه مدت", round(statistics.median(durations), 1), "s")
    else:
        metrics["avg_duration"] = unavailable("avg_duration", "میانگین مدت")

    # --- تناوب انتشار -----------------------------------------------------
    span = _span_days(sample)
    if span and len(sample) > 1:
        per_day = safe_div(len(sample) - 1, span)
        metrics["upload_frequency_days"] = calculated(
            "upload_frequency_days", "فاصله روزهای انتشار",
            round(span / (len(sample) - 1), 2), "days",
            note="میانگین فاصله انتشار در نمونه تحلیل‌شده")
        metrics["videos_per_month"] = calculated(
            "videos_per_month", "ویدیو در ماه",
            round(per_day * 30.44, 2) if per_day else None,
            note="محاسبه‌شده از نمونه تحلیل‌شده")
        metrics["videos_per_week"] = calculated(
            "videos_per_week", "ویدیو در هفته",
            round(per_day * 7, 2) if per_day else None)
    else:
        metrics["upload_frequency_days"] = unavailable(
            "upload_frequency_days", "فاصله روزهای انتشار", "ویدیوی تاریخ‌دار کافی نیست")
        metrics["videos_per_month"] = unavailable("videos_per_month", "ویدیو در ماه")

    # --- بازدید روزانه و ماهانه -------------------------------------------
    if vpds:
        metrics["avg_views_per_day"] = calculated(
            "avg_views_per_day", "میانگین بازدید روزانه", round(statistics.fmean(vpds), 1),
            note="میانگین (بازدید تقسیم بر روزهای گذشته از انتشار) هر ویدیو")
        metrics["median_views_per_day"] = calculated(
            "median_views_per_day", "میانه بازدید روزانه", round(statistics.median(vpds), 1))
    else:
        metrics["avg_views_per_day"] = unavailable("avg_views_per_day", "میانگین بازدید روزانه")

    # خروجی ماه اخیر: بازدید ویدیوهای منتشرشده در ۳۰ روز گذشته.
    now_ts = datetime.now(timezone.utc).timestamp()
    recent = [v for v in sample if v.get("timestamp") and now_ts - v["timestamp"] <= 30 * 86400]
    if recent and any(v.get("view_count") is not None for v in recent):
        metrics["views_last_30d_uploads"] = calculated(
            "views_last_30d_uploads", "بازدید ویدیوهای ۳۰ روز اخیر",
            sum(v.get("view_count") or 0 for v in recent),
            note="مجموع بازدید ویدیوهای منتشرشده در ۳۰ روز گذشته")
        metrics["uploads_last_30d"] = calculated(
            "uploads_last_30d", "انتشار در ۳۰ روز اخیر", len(recent))
    else:
        metrics["uploads_last_30d"] = calculated("uploads_last_30d", "انتشار در ۳۰ روز اخیر",
                                                 len(recent) if sample else None)

    # بازدید ماهانه تخمینی = میانگین بازدید روزانه نمونه × ۳۰٫۴۴.
    if vpds:
        est_monthly = statistics.fmean(vpds) * len(sample) * 30.44 / max(len(sample), 1)
        metrics["est_monthly_views_per_video"] = calculated(
            "est_monthly_views_per_video", "بازدید ماهانه تخمینی هر ویدیو",
            round(est_monthly, 1),
            note="میانگین بازدید روزانه × ۳۰٫۴۴ — یک برآورد است، نه آمار یوتیوب")
    if vpds and len(sample):
        channel_daily = sum(vpds)
        metrics["est_channel_monthly_views"] = calculated(
            "est_channel_monthly_views", "بازدید ماهانه تخمینی (نمونه)",
            round(channel_daily * 30.44, 1),
            note="مجموع بازدید روزانه ویدیوهای تحلیل‌شده × ۳۰٫۴۴. ویدیوهای قدیمی "
                 "را در بر نمی‌گیرد، پس برای کانال‌های بزرگ کمتر از واقع است.")

    # --- شورتز در برابر ویدیوی بلند ---------------------------------------
    typed = [v for v in videos if v.get("duration") is not None or v.get("is_short")]
    if typed:
        shorts = sum(1 for v in typed if v.get("is_short"))
        longs = len(typed) - shorts
        metrics["shorts_count"] = calculated("shorts_count", "شورتز در نمونه", shorts)
        metrics["longform_count"] = calculated("longform_count", "ویدیوی بلند در نمونه", longs)
        metrics["shorts_ratio"] = calculated(
            "shorts_ratio", "سهم شورتز", round(shorts / len(typed) * 100, 1), "%",
            note="سهم ویدیوهای شناسایی‌شده به عنوان شورتز در نمونه")
    else:
        metrics["shorts_ratio"] = unavailable("shorts_ratio", "سهم شورتز",
                                              "مدت زمان ویدیوها موجود نیست")

    # --- تعامل ------------------------------------------------------------
    paired_likes = [(v["like_count"], v["view_count"]) for v in sample
                    if to_int(v.get("like_count")) is not None
                    and to_int(v.get("view_count"))]
    if paired_likes:
        rate = sum(l for l, _ in paired_likes) / sum(vw for _, vw in paired_likes) * 100
        metrics["like_rate"] = calculated(
            "like_rate", "نرخ پسند", round(rate, 3), "%",
            note="مجموع لایک تقسیم بر مجموع بازدید ویدیوهایی که هر دو را دارند")
        metrics["avg_likes"] = calculated(
            "avg_likes", "میانگین پسند", round(statistics.fmean(likes), 1) if likes else None)
    else:
        metrics["like_rate"] = unavailable("like_rate", "نرخ پسند",
                                           "آمار لایک برای این نمونه موجود نیست")

    paired_comments = [(v["comment_count"], v["view_count"]) for v in sample
                       if to_int(v.get("comment_count")) is not None
                       and to_int(v.get("view_count"))]
    if paired_comments:
        rate = sum(c for c, _ in paired_comments) / sum(vw for _, vw in paired_comments) * 100
        metrics["comment_rate"] = calculated(
            "comment_rate", "نرخ دیدگاه", round(rate, 4), "%")
        metrics["avg_comments"] = calculated(
            "avg_comments", "میانگین دیدگاه",
            round(statistics.fmean(comments), 1) if comments else None)
    else:
        metrics["comment_rate"] = unavailable("comment_rate", "نرخ دیدگاه",
                                              "تعداد دیدگاه‌ها موجود نیست")

    if paired_likes or paired_comments:
        interactions = sum(l for l, _ in paired_likes) + sum(c for c, _ in paired_comments)
        base_views = sum(vw for _, vw in (paired_likes or paired_comments))
        metrics["engagement_rate"] = calculated(
            "engagement_rate", "نرخ تعامل",
            round(interactions / base_views * 100, 3) if base_views else None, "%",
            note="(لایک + دیدگاه) تقسیم بر بازدید، در ویدیوهایی که این آمار را دارند")
    else:
        metrics["engagement_rate"] = unavailable("engagement_rate", "نرخ تعامل")

    # --- نسبت بازدید به مشترک ---------------------------------------------
    subs = channel.get("subscriber_count")
    avg_views_metric = metrics.get("avg_views")
    if subs and avg_views_metric and avg_views_metric.value:
        metrics["views_per_subscriber"] = calculated(
            "views_per_subscriber", "بازدید به ازای هر مشترک",
            round(avg_views_metric.value / subs, 4),
            note="میانگین بازدید تقسیم بر مشترکان. بالاتر از حدود ۰٫۱ یعنی دیده‌شدن "
                 "قوی فراتر از مشترکان.")
    else:
        metrics["views_per_subscriber"] = unavailable(
            "views_per_subscriber", "بازدید به ازای هر مشترک",
            "تعداد مشترکان عمومی نیست" if not subs else "داده بازدید موجود نیست")

    # --- روند --------------------------------------------------------------
    metrics.update(_trend_metrics(sample))

    summary = {k: (m.value if isinstance(m, Metric) else None) for k, m in metrics.items()}
    out = {k: m.to_dict() for k, m in metrics.items()}
    out["_summary"] = summary
    return out


def _trend_metrics(videos: list[dict[str, Any]]) -> dict[str, Metric]:
    """مقایسه نیمه جدیدتر نمونه با نیمه قدیمی‌تر آن."""
    dated = sorted([v for v in videos if v.get("timestamp") and v.get("view_count") is not None],
                   key=lambda v: v["timestamp"])
    if len(dated) < 4:
        return {"trend": unavailable("trend", "روند عملکرد اخیر",
                                     "حداقل ۴ ویدیوی تاریخ‌دار لازم است")}
    half = len(dated) // 2
    older, newer = dated[:half], dated[half:]
    # مقایسه بر پایه بازدید روزانه تا زمان بیشترِ در دسترس بودن ویدیوهای قدیمی خنثی شود.
    def mean_vpd(rows: list[dict[str, Any]]) -> Optional[float]:
        vals = [r["views_per_day"] for r in rows if r.get("views_per_day") is not None]
        return statistics.fmean(vals) if vals else None

    old_v, new_v = mean_vpd(older), mean_vpd(newer)
    if not old_v or not new_v:
        return {"trend": unavailable("trend", "روند عملکرد اخیر")}
    change = (new_v - old_v) / old_v * 100
    if change >= 15:
        label = "صعودی"
    elif change <= -15:
        label = "نزولی"
    else:
        label = "پایدار"
    return {
        "trend": calculated("trend", "روند عملکرد اخیر", label,
                            note="نیمه جدیدتر نمونه در برابر نیمه قدیمی‌تر، بر پایه بازدید روزانه"),
        "trend_change_pct": calculated("trend_change_pct", "تغییر روند",
                                       round(change, 1), "%"),
    }


def compute_video_metrics(video: dict[str, Any],
                          subscriber_count: Optional[int] = None) -> dict[str, Any]:
    """شاخص‌های محاسبه‌شده برای هر ویدیو."""
    metrics: dict[str, Metric] = {}
    views = to_int(video.get("view_count"))
    likes = to_int(video.get("like_count"))
    comments = to_int(video.get("comment_count"))
    days = days_since(video.get("timestamp"), video.get("upload_date"))

    metrics["views_per_day"] = calculated(
        "views_per_day", "بازدید روزانه",
        round(views / days, 1) if views is not None and days else None,
        note="بازدید تقسیم بر روزهای گذشته از انتشار")
    metrics["days_online"] = calculated(
        "days_online", "روزهای گذشته از انتشار", round(days, 1) if days else None, "days")
    metrics["like_rate"] = calculated(
        "like_rate", "نرخ پسند",
        round(likes / views * 100, 3) if likes is not None and views else None, "%",
        note="لایک تقسیم بر بازدید")
    metrics["comment_rate"] = calculated(
        "comment_rate", "نرخ دیدگاه",
        round(comments / views * 100, 4) if comments is not None and views else None, "%",
        note="دیدگاه تقسیم بر بازدید")
    if likes is not None or comments is not None:
        total = (likes or 0) + (comments or 0)
        metrics["engagement_rate"] = calculated(
            "engagement_rate", "نرخ تعامل",
            round(total / views * 100, 3) if views else None, "%")
    else:
        metrics["engagement_rate"] = unavailable("engagement_rate", "نرخ تعامل")

    if subscriber_count and views:
        metrics["views_per_subscriber"] = calculated(
            "views_per_subscriber", "بازدید به ازای هر مشترک",
            round(views / subscriber_count, 4))
    else:
        metrics["views_per_subscriber"] = unavailable(
            "views_per_subscriber", "بازدید به ازای هر مشترک",
            "تعداد مشترکان کانال در دسترس نیست")

    out = {k: m.to_dict() for k, m in metrics.items()}
    out["_summary"] = {k: m.value for k, m in metrics.items()}
    return out
