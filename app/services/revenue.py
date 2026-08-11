"""Estimated revenue modelling.

Everything produced here is an ESTIMATE derived from a user-supplied RPM. It is
never presented as official YouTube revenue data, and no live exchange rate is
fetched - the conversion factor is whatever the user typed in Settings.
"""
from __future__ import annotations

from typing import Any, Optional

from app.models.schemas import Metric, estimated, unavailable

DISCLAIMER = ("Estimated revenue based on the RPM you entered. This is a rough "
              "projection from public view counts - not YouTube data and not "
              "actual earnings.")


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
    """Apply the user's manual currency rate. Rate 1.0 keeps USD."""
    if amount_usd is None:
        return None
    try:
        rate = float(settings.get("currency_rate", 1.0)) or 1.0
    except (TypeError, ValueError):
        rate = 1.0
    return amount_usd * rate


def compute_revenue(competitor: dict[str, Any], metrics_summary: dict[str, Any],
                    settings: dict[str, Any]) -> dict[str, Any]:
    """Estimate monthly revenue from the analyzed sample.

    Monthly views are approximated as the sum of per-video views/day across the
    analyzed sample x 30.44 days. That deliberately ignores the back catalogue,
    so for large channels it is a floor, not a ceiling.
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
            "est_monthly_views", "Est. monthly views", round(monthly_views, 0),
            note="Sum of views/day across analyzed videos x 30.44")
        metrics["est_monthly_revenue"] = estimated(
            "est_monthly_revenue", "Est. monthly revenue",
            round(convert(monthly_usd, settings) or 0, 2), currency,
            note=f"Monthly views / 1000 x RPM {rpm}")
        metrics["est_annual_revenue"] = estimated(
            "est_annual_revenue", "Est. annual revenue",
            round(convert(monthly_usd * 12, settings) or 0, 2), currency,
            note="Monthly estimate x 12 - highly speculative")
        if videos_per_month:
            metrics["est_revenue_per_video"] = estimated(
                "est_revenue_per_video", "Est. revenue per video",
                round(convert(monthly_usd / videos_per_month, settings) or 0, 2), currency,
                note="Monthly estimate / videos per month")
        avg_views = metrics_summary.get("avg_views")
        if avg_views:
            metrics["est_revenue_per_video_avg"] = estimated(
                "est_revenue_per_video_avg", "Est. revenue per average video",
                round(convert(avg_views / 1000.0 * rpm, settings) or 0, 2), currency,
                note="Average views / 1000 x RPM (lifetime per video)")
            subs = metrics_summary.get("subscriber_count")
            if subs:
                metrics["revenue_efficiency"] = estimated(
                    "revenue_efficiency", "Est. revenue per 1k subscribers",
                    round((convert(monthly_usd, settings) or 0) / (subs / 1000.0), 2),
                    currency, note="Monthly estimate per 1,000 subscribers")
    else:
        metrics["est_monthly_revenue"] = unavailable(
            "est_monthly_revenue", "Est. monthly revenue",
            "Not enough dated videos with view counts to project monthly views")

    return {
        "enabled": True,
        "rpm": rpm,
        "currency": currency,
        "currency_rate": settings.get("currency_rate", 1.0),
        "disclaimer": DISCLAIMER,
        "metrics": {k: m.to_dict() for k, m in metrics.items()},
        "_summary": {k: m.value for k, m in metrics.items()},
    }
