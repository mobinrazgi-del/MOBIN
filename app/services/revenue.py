"""مدل‌سازی درآمد تخمینی.

هر چیزی که اینجا تولید می‌شود یک «تخمین» بر پایه RPM واردشده توسط کاربر است.
هرگز به‌عنوان داده رسمی درآمد یوتیوب ارائه نمی‌شود و هیچ نرخ ارز زنده‌ای دریافت
نمی‌گردد — ضریب تبدیل همان چیزی است که کاربر در تنظیمات وارد کرده است.
"""
from __future__ import annotations

from typing import Any, Optional

from app.models.schemas import Metric, estimated, unavailable

DISCLAIMER = ("درآمد تخمینی بر پایه RPM وارد‌شده توسط شماست. این فقط یک برآورد "
              "تقریبی از روی بازدیدهای عمومی است — نه داده یوتیوب و نه درآمد واقعی.")


def effective_rpm(competitor: dict[str, Any], settings: dict[str, Any]) -> float:
    custom = competitor.get("custom_rpm")
    if custom is not None:
        try:
            return float(custom)
        except (TypeError, ValueError):
            pass
    try:
        return float(settings.get("global_rpm", 2.0))
    except (TypeError, ValueError):
        return 2.0


def convert(amount_usd: Optional[float], settings: dict[str, Any]) -> Optional[float]:
    """اعمال نرخ تبدیل دستی کاربر. نرخ ۱٫۰ یعنی همان دلار باقی می‌ماند."""
    if amount_usd is None:
        return None
    try:
        rate = float(settings.get("currency_rate", 1.0)) or 1.0
    except (TypeError, ValueError):
        rate = 1.0
    return amount_usd * rate


def compute_revenue(competitor: dict[str, Any], metrics_summary: dict[str, Any],
                    settings: dict[str, Any]) -> dict[str, Any]:
    """تخمین درآمد ماهانه از روی نمونه تحلیل‌شده.

    بازدید ماهانه تقریباً برابر است با مجموع بازدید روزانه ویدیوهای نمونه ضربدر
    ۳۰٫۴۴ روز. این محاسبه عمداً ویدیوهای قدیمی کانال را نادیده می‌گیرد، پس برای
    کانال‌های بزرگ یک کف است، نه سقف.
    """
    rpm = effective_rpm(competitor, settings)
    currency = settings.get("currency_code", "USD")
    metrics: dict[str, Metric] = {}

    monthly_views = metrics_summary.get("est_channel_monthly_views")
    videos_per_month = metrics_summary.get("videos_per_month")

    if not settings.get("revenue_mode"):
        return {"enabled": False, "rpm": rpm, "currency": currency,
                "disclaimer": DISCLAIMER, "metrics": {}, "_summary": {}}

    if monthly_views:
        monthly_usd = monthly_views / 1000.0 * rpm
        metrics["est_monthly_views"] = estimated(
            "est_monthly_views", "بازدید ماهانه تخمینی", round(monthly_views, 0),
            note="مجموع بازدید روزانه ویدیوهای تحلیل‌شده × ۳۰٫۴۴")
        metrics["est_monthly_revenue"] = estimated(
            "est_monthly_revenue", "درآمد ماهانه تخمینی",
            round(convert(monthly_usd, settings) or 0, 2), currency,
            note=f"بازدید ماهانه ÷ ۱۰۰۰ × RPM {rpm}")
        metrics["est_annual_revenue"] = estimated(
            "est_annual_revenue", "درآمد سالانه تخمینی",
            round(convert(monthly_usd * 12, settings) or 0, 2), currency,
            note="برآورد ماهانه × ۱۲ — بسیار تقریبی")
        if videos_per_month:
            metrics["est_revenue_per_video"] = estimated(
                "est_revenue_per_video", "درآمد تخمینی هر ویدیو",
                round(convert(monthly_usd / videos_per_month, settings) or 0, 2), currency,
                note="برآورد ماهانه ÷ تعداد ویدیو در ماه")
        avg_views = metrics_summary.get("avg_views")
        if avg_views:
            metrics["est_revenue_per_video_avg"] = estimated(
                "est_revenue_per_video_avg", "درآمد تخمینی ویدیوی متوسط",
                round(convert(avg_views / 1000.0 * rpm, settings) or 0, 2), currency,
                note="میانگین بازدید ÷ ۱۰۰۰ × RPM (کل عمر هر ویدیو)")
            subs = metrics_summary.get("subscriber_count")
            if subs:
                metrics["revenue_efficiency"] = estimated(
                    "revenue_efficiency", "درآمد تخمینی به ازای هر ۱۰۰۰ مشترک",
                    round((convert(monthly_usd, settings) or 0) / (subs / 1000.0), 2),
                    currency, note="برآورد ماهانه به ازای هر ۱۰۰۰ مشترک")
    else:
        metrics["est_monthly_revenue"] = unavailable(
            "est_monthly_revenue", "درآمد ماهانه تخمینی",
            "ویدیوی تاریخ‌دار با آمار بازدید برای برآورد بازدید ماهانه کافی نیست")

    return {
        "enabled": True,
        "rpm": rpm,
        "currency": currency,
        "currency_rate": settings.get("currency_rate", 1.0),
        "disclaimer": DISCLAIMER,
        "metrics": {k: m.to_dict() for k, m in metrics.items()},
        "_summary": {k: m.value for k, m in metrics.items()},
    }
