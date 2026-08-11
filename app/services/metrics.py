"""Deterministic metric calculations.

Every function here works only on data that was actually collected. When the
inputs are missing the result is ``None``, which the UI renders as "N/A".
Nothing in this module contacts the network or guesses at values.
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
    """Days between the oldest and newest upload in the sample."""
    stamps = [v["timestamp"] for v in videos if v.get("timestamp")]
    if len(stamps) < 2:
        return None
    return max((max(stamps) - min(stamps)) / 86400.0, 1.0)


def compute_channel_metrics(channel: dict[str, Any],
                            videos: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute the full channel metric set.

    Returns a dict of ``{key: Metric.to_dict()}`` plus a ``_summary`` block of
    plain numbers used by charts, sorting and exports.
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

    # --- collected channel facts -----------------------------------------
    metrics["subscriber_count"] = collected(
        "subscriber_count", "Subscribers", channel.get("subscriber_count"))
    metrics["total_views"] = collected(
        "total_views", "Total channel views", channel.get("total_views"))
    metrics["video_count"] = collected(
        "video_count", "Total videos", channel.get("video_count"))
    metrics["country"] = collected("country", "Country", channel.get("country"))
    metrics["created_date"] = Metric(
        "created_date", "Channel created", channel.get("created_date"),
        note="yt-dlp does not expose channel creation date")

    metrics["sample_size"] = calculated(
        "sample_size", "Videos analyzed", len(videos),
        note="Recent uploads collected for this analysis")

    # --- view distribution ------------------------------------------------
    if views:
        metrics["avg_views"] = calculated("avg_views", "Average views",
                                          round(statistics.fmean(views), 1))
        metrics["median_views"] = calculated("median_views", "Median views",
                                             round(statistics.median(views), 1))
        metrics["max_views"] = calculated("max_views", "Best video views", max(views))
        metrics["min_views"] = calculated("min_views", "Worst video views", min(views))
        metrics["total_sample_views"] = calculated(
            "total_sample_views", "Views in sample", sum(views))
        if len(views) > 1:
            metrics["views_stdev"] = calculated(
                "views_stdev", "Views spread (std dev)", round(statistics.stdev(views), 1))
    else:
        for key, label in [("avg_views", "Average views"), ("median_views", "Median views"),
                           ("max_views", "Best video views"), ("min_views", "Worst video views")]:
            metrics[key] = unavailable(key, label, "No view counts available")

    # --- duration ---------------------------------------------------------
    if durations:
        metrics["avg_duration"] = calculated(
            "avg_duration", "Average duration", round(statistics.fmean(durations), 1), "s")
        metrics["median_duration"] = calculated(
            "median_duration", "Median duration", round(statistics.median(durations), 1), "s")
    else:
        metrics["avg_duration"] = unavailable("avg_duration", "Average duration")

    # --- cadence ----------------------------------------------------------
    span = _span_days(sample)
    if span and len(sample) > 1:
        per_day = safe_div(len(sample) - 1, span)
        metrics["upload_frequency_days"] = calculated(
            "upload_frequency_days", "Days between uploads",
            round(span / (len(sample) - 1), 2), "days",
            note="Average gap across the analyzed sample")
        metrics["videos_per_month"] = calculated(
            "videos_per_month", "Videos per month",
            round(per_day * 30.44, 2) if per_day else None,
            note="Derived from the analyzed sample")
        metrics["videos_per_week"] = calculated(
            "videos_per_week", "Videos per week",
            round(per_day * 7, 2) if per_day else None)
    else:
        metrics["upload_frequency_days"] = unavailable(
            "upload_frequency_days", "Days between uploads", "Not enough dated videos")
        metrics["videos_per_month"] = unavailable("videos_per_month", "Videos per month")

    # --- views per day / month -------------------------------------------
    if vpds:
        metrics["avg_views_per_day"] = calculated(
            "avg_views_per_day", "Average views/day", round(statistics.fmean(vpds), 1),
            note="Mean of per-video (views / days since upload)")
        metrics["median_views_per_day"] = calculated(
            "median_views_per_day", "Median views/day", round(statistics.median(vpds), 1))
    else:
        metrics["avg_views_per_day"] = unavailable("avg_views_per_day", "Average views/day")

    # Recent monthly output: views published in the last 30 days.
    now_ts = datetime.now(timezone.utc).timestamp()
    recent = [v for v in sample if v.get("timestamp") and now_ts - v["timestamp"] <= 30 * 86400]
    if recent and any(v.get("view_count") is not None for v in recent):
        metrics["views_last_30d_uploads"] = calculated(
            "views_last_30d_uploads", "Views on last-30-day uploads",
            sum(v.get("view_count") or 0 for v in recent),
            note="Total views accumulated by videos published in the last 30 days")
        metrics["uploads_last_30d"] = calculated(
            "uploads_last_30d", "Uploads in last 30 days", len(recent))
    else:
        metrics["uploads_last_30d"] = calculated("uploads_last_30d", "Uploads in last 30 days",
                                                 len(recent) if sample else None)

    # Estimated monthly views = mean views/day of the sample x 30.44.
    if vpds:
        est_monthly = statistics.fmean(vpds) * len(sample) * 30.44 / max(len(sample), 1)
        metrics["est_monthly_views_per_video"] = calculated(
            "est_monthly_views_per_video", "Est. monthly views per video",
            round(est_monthly, 1),
            note="Average views/day x 30.44 - a projection, not a YouTube figure")
    if vpds and len(sample):
        channel_daily = sum(vpds)
        metrics["est_channel_monthly_views"] = calculated(
            "est_channel_monthly_views", "Est. monthly views (sample)",
            round(channel_daily * 30.44, 1),
            note="Sum of views/day across analyzed videos x 30.44. Excludes the "
                 "back catalogue, so it understates large channels.")

    # --- shorts vs long-form ---------------------------------------------
    typed = [v for v in videos if v.get("duration") is not None or v.get("is_short")]
    if typed:
        shorts = sum(1 for v in typed if v.get("is_short"))
        longs = len(typed) - shorts
        metrics["shorts_count"] = calculated("shorts_count", "Shorts in sample", shorts)
        metrics["longform_count"] = calculated("longform_count", "Long-form in sample", longs)
        metrics["shorts_ratio"] = calculated(
            "shorts_ratio", "Shorts share", round(shorts / len(typed) * 100, 1), "%",
            note="Share of the analyzed sample detected as Shorts")
    else:
        metrics["shorts_ratio"] = unavailable("shorts_ratio", "Shorts share",
                                              "No durations available")

    # --- engagement -------------------------------------------------------
    paired_likes = [(v["like_count"], v["view_count"]) for v in sample
                    if to_int(v.get("like_count")) is not None
                    and to_int(v.get("view_count"))]
    if paired_likes:
        rate = sum(l for l, _ in paired_likes) / sum(vw for _, vw in paired_likes) * 100
        metrics["like_rate"] = calculated(
            "like_rate", "Like rate", round(rate, 3), "%",
            note="Total likes / total views across videos that reported both")
        metrics["avg_likes"] = calculated(
            "avg_likes", "Average likes", round(statistics.fmean(likes), 1) if likes else None)
    else:
        metrics["like_rate"] = unavailable("like_rate", "Like rate",
                                           "Likes not available for this sample")

    paired_comments = [(v["comment_count"], v["view_count"]) for v in sample
                       if to_int(v.get("comment_count")) is not None
                       and to_int(v.get("view_count"))]
    if paired_comments:
        rate = sum(c for c, _ in paired_comments) / sum(vw for _, vw in paired_comments) * 100
        metrics["comment_rate"] = calculated(
            "comment_rate", "Comment rate", round(rate, 4), "%")
        metrics["avg_comments"] = calculated(
            "avg_comments", "Average comments",
            round(statistics.fmean(comments), 1) if comments else None)
    else:
        metrics["comment_rate"] = unavailable("comment_rate", "Comment rate",
                                              "Comment counts not available")

    if paired_likes or paired_comments:
        interactions = sum(l for l, _ in paired_likes) + sum(c for c, _ in paired_comments)
        base_views = sum(vw for _, vw in (paired_likes or paired_comments))
        metrics["engagement_rate"] = calculated(
            "engagement_rate", "Engagement rate",
            round(interactions / base_views * 100, 3) if base_views else None, "%",
            note="(likes + comments) / views on videos reporting those fields")
    else:
        metrics["engagement_rate"] = unavailable("engagement_rate", "Engagement rate")

    # --- views to subscriber ratio ---------------------------------------
    subs = channel.get("subscriber_count")
    avg_views_metric = metrics.get("avg_views")
    if subs and avg_views_metric and avg_views_metric.value:
        metrics["views_per_subscriber"] = calculated(
            "views_per_subscriber", "Views per subscriber",
            round(avg_views_metric.value / subs, 4),
            note="Average views / subscribers. Above ~0.1 suggests strong reach "
                 "beyond the subscriber base.")
    else:
        metrics["views_per_subscriber"] = unavailable(
            "views_per_subscriber", "Views per subscriber",
            "Subscriber count not public" if not subs else "No view data")

    # --- trend ------------------------------------------------------------
    metrics.update(_trend_metrics(sample))

    summary = {k: (m.value if isinstance(m, Metric) else None) for k, m in metrics.items()}
    out = {k: m.to_dict() for k, m in metrics.items()}
    out["_summary"] = summary
    return out


def _trend_metrics(videos: list[dict[str, Any]]) -> dict[str, Metric]:
    """Compare the newer half of the sample against the older half."""
    dated = sorted([v for v in videos if v.get("timestamp") and v.get("view_count") is not None],
                   key=lambda v: v["timestamp"])
    if len(dated) < 4:
        return {"trend": unavailable("trend", "Recent performance trend",
                                     "Needs at least 4 dated videos")}
    half = len(dated) // 2
    older, newer = dated[:half], dated[half:]
    # Compare views/day so that older videos' extra accumulation time is neutralised.
    def mean_vpd(rows: list[dict[str, Any]]) -> Optional[float]:
        vals = [r["views_per_day"] for r in rows if r.get("views_per_day") is not None]
        return statistics.fmean(vals) if vals else None

    old_v, new_v = mean_vpd(older), mean_vpd(newer)
    if not old_v or not new_v:
        return {"trend": unavailable("trend", "Recent performance trend")}
    change = (new_v - old_v) / old_v * 100
    if change >= 15:
        label = "Rising"
    elif change <= -15:
        label = "Declining"
    else:
        label = "Stable"
    return {
        "trend": calculated("trend", "Recent performance trend", label,
                            note="Newer half vs older half of the sample, by views/day"),
        "trend_change_pct": calculated("trend_change_pct", "Trend change",
                                       round(change, 1), "%"),
    }


def compute_video_metrics(video: dict[str, Any],
                          subscriber_count: Optional[int] = None) -> dict[str, Any]:
    """Per-video derived metrics."""
    metrics: dict[str, Metric] = {}
    views = to_int(video.get("view_count"))
    likes = to_int(video.get("like_count"))
    comments = to_int(video.get("comment_count"))
    days = days_since(video.get("timestamp"), video.get("upload_date"))

    metrics["views_per_day"] = calculated(
        "views_per_day", "Views per day",
        round(views / days, 1) if views is not None and days else None,
        note="views / days since upload")
    metrics["days_online"] = calculated(
        "days_online", "Days online", round(days, 1) if days else None, "days")
    metrics["like_rate"] = calculated(
        "like_rate", "Like rate",
        round(likes / views * 100, 3) if likes is not None and views else None, "%",
        note="likes / views")
    metrics["comment_rate"] = calculated(
        "comment_rate", "Comment rate",
        round(comments / views * 100, 4) if comments is not None and views else None, "%",
        note="comments / views")
    if likes is not None or comments is not None:
        total = (likes or 0) + (comments or 0)
        metrics["engagement_rate"] = calculated(
            "engagement_rate", "Engagement rate",
            round(total / views * 100, 3) if views else None, "%")
    else:
        metrics["engagement_rate"] = unavailable("engagement_rate", "Engagement rate")

    if subscriber_count and views:
        metrics["views_per_subscriber"] = calculated(
            "views_per_subscriber", "Views per subscriber",
            round(views / subscriber_count, 4))
    else:
        metrics["views_per_subscriber"] = unavailable(
            "views_per_subscriber", "Views per subscriber",
            "Channel subscriber count not available")

    out = {k: m.to_dict() for k, m in metrics.items()}
    out["_summary"] = {k: m.value for k, m in metrics.items()}
    return out
