"""HTTP API. All endpoints are local-only JSON, consumed by the frontend."""
from __future__ import annotations

import json
from typing import Any, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, Response

from app.config import EXPORT_DIR
from app.database import repository as repo
from app.services import analyzer, comparison, exporter, system_status
from app.services.revenue import compute_revenue
from app.services.title_analyzer import analyze_title
from app.utils.urls import parse_youtube_url

router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# System
# ---------------------------------------------------------------------------

@router.get("/status")
def get_status() -> dict[str, Any]:
    return system_status.collect_status()


@router.get("/logs")
def get_logs(limit: int = Query(25, ge=1, le=200)) -> dict[str, Any]:
    return {"logs": repo.recent_logs(limit)}


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

@router.get("/settings")
def read_settings() -> dict[str, Any]:
    return repo.get_settings()


@router.post("/settings")
def write_settings(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    coerced: dict[str, Any] = {}
    ints = {"max_videos", "deep_workers", "socket_timeout", "retries", "shorts_max_duration"}
    floats = {"global_rpm", "currency_rate"}
    bools = {"deep_fetch", "include_shorts_tab", "revenue_mode"}
    for key, value in payload.items():
        try:
            if key in ints:
                coerced[key] = max(1, int(value))
            elif key in floats:
                coerced[key] = max(0.0, float(value))
            elif key in bools:
                coerced[key] = bool(value)
            elif key == "currency_code":
                coerced[key] = str(value).strip().upper()[:6] or "USD"
            else:
                coerced[key] = value
        except (TypeError, ValueError):
            raise HTTPException(400, f"Invalid value for setting '{key}'")
    if "max_videos" in coerced:
        coerced["max_videos"] = min(coerced["max_videos"], 200)
    if "deep_workers" in coerced:
        coerced["deep_workers"] = min(coerced["deep_workers"], 8)
    return repo.update_settings(coerced)


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------

@router.post("/analyze")
def start_analyze(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    url = (payload.get("url") or "").strip()
    if not url:
        raise HTTPException(400, "Please paste a YouTube channel or video URL.")
    status = system_status.collect_status()
    if not status["can_analyze"]:
        raise HTTPException(
            503, "yt-dlp is not available on this computer, so analysis cannot run. "
                 "See the System Status page.")
    job = analyzer.start_analysis(url)
    return job.to_dict()


@router.get("/analyze/{job_id}")
def job_status(job_id: str) -> dict[str, Any]:
    job = analyzer.get_job(job_id)
    if job is None:
        raise HTTPException(404, "That analysis job is no longer available.")
    return job.to_dict()


@router.get("/jobs")
def recent_jobs(limit: int = Query(10, ge=1, le=50)) -> dict[str, Any]:
    return {"jobs": analyzer.list_jobs(limit)}


@router.post("/detect")
def detect_url(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    return parse_youtube_url(payload.get("url") or "").to_dict()


# ---------------------------------------------------------------------------
# Competitors
# ---------------------------------------------------------------------------

@router.get("/competitors")
def list_competitors() -> dict[str, Any]:
    competitors = repo.list_competitors()
    settings = repo.get_settings()
    for c in competitors:
        summary = (c.get("metrics") or {}).get("_summary", {})
        c["metrics_summary"] = summary
        c["metrics"] = {k: v for k, v in (c.get("metrics") or {}).items()
                        if not k.startswith("_")}
        if settings.get("revenue_mode"):
            c["revenue"] = compute_revenue(c, summary, settings)
    return {"competitors": competitors, "settings": settings}


@router.get("/competitors/{competitor_id}")
def get_competitor(competitor_id: int) -> dict[str, Any]:
    view = analyzer.build_competitor_view(competitor_id)
    if view is None:
        raise HTTPException(404, "Competitor not found.")
    return view


@router.patch("/competitors/{competitor_id}")
def patch_competitor(competitor_id: int, payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    if "display_name" in payload:
        name = (payload["display_name"] or "").strip()
        if not name:
            raise HTTPException(400, "Name cannot be empty.")
        if not repo.rename_competitor(competitor_id, name):
            raise HTTPException(404, "Competitor not found.")
    if "custom_rpm" in payload:
        raw = payload["custom_rpm"]
        rpm: Optional[float]
        if raw in (None, "", "null"):
            rpm = None
        else:
            try:
                rpm = max(0.0, float(raw))
            except (TypeError, ValueError):
                raise HTTPException(400, "RPM must be a number.")
        repo.set_custom_rpm(competitor_id, rpm)
    competitor = repo.get_competitor(competitor_id)
    if competitor is None:
        raise HTTPException(404, "Competitor not found.")
    return competitor


@router.delete("/competitors/{competitor_id}")
def delete_competitor(competitor_id: int) -> dict[str, Any]:
    if not repo.delete_competitor(competitor_id):
        raise HTTPException(404, "Competitor not found.")
    return {"deleted": True, "id": competitor_id}


@router.post("/competitors/{competitor_id}/reanalyze")
def reanalyze(competitor_id: int) -> dict[str, Any]:
    competitor = repo.get_competitor(competitor_id)
    if competitor is None:
        raise HTTPException(404, "Competitor not found.")
    url = competitor.get("channel_url") or competitor.get("source_url")
    if not url:
        raise HTTPException(400, "No stored URL for this competitor.")
    return analyzer.start_analysis(url).to_dict()


# ---------------------------------------------------------------------------
# Videos
# ---------------------------------------------------------------------------

@router.get("/videos/{video_id}")
def get_video(video_id: str, competitor_id: Optional[int] = None) -> dict[str, Any]:
    view = analyzer.build_video_view(video_id, competitor_id)
    if view is None:
        raise HTTPException(
            404, "That video has not been analyzed yet. Paste its URL in Add Competitor.")
    return view


@router.post("/title-analysis")
def title_analysis(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    return analyze_title(payload.get("title"))


# ---------------------------------------------------------------------------
# Comparison and leaderboard
# ---------------------------------------------------------------------------

@router.get("/compare")
def compare(ids: str = Query("", description="Comma separated competitor ids")) -> dict[str, Any]:
    try:
        parsed = [int(x) for x in ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(400, "Invalid competitor id list.")
    if not parsed:
        raise HTTPException(400, "Select at least one competitor to compare.")
    return comparison.build_comparison(parsed)


@router.get("/leaderboard")
def leaderboard(sort: str = Query("avg_views")) -> dict[str, Any]:
    return comparison.build_leaderboard(sort)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def _ids(ids: str) -> Optional[list[int]]:
    values = [int(x) for x in ids.split(",") if x.strip().isdigit()]
    return values or None


@router.get("/export/json")
def export_json(ids: str = Query(""), download: bool = Query(True)) -> Response:
    payload = exporter.build_json_payload(_ids(ids))
    if not download:
        return JSONResponse(payload)
    path, filename = exporter.export_json(_ids(ids))
    return FileResponse(path, media_type="application/json", filename=filename)


@router.get("/export/csv")
def export_csv(kind: str = Query("videos"), ids: str = Query("")) -> Response:
    if kind not in {"videos", "summary"}:
        raise HTTPException(400, "kind must be 'videos' or 'summary'")
    path, filename = exporter.export_csv(kind, _ids(ids))
    return FileResponse(path, media_type="text/csv", filename=filename)


@router.get("/exports")
def list_exports() -> dict[str, Any]:
    return {"exports": exporter.list_exports(), "folder": str(EXPORT_DIR)}


@router.get("/exports/{name}")
def download_export(name: str) -> Response:
    safe = (EXPORT_DIR / name).resolve()
    if safe.parent != EXPORT_DIR.resolve() or not safe.exists():
        raise HTTPException(404, "Export file not found.")
    media = "application/json" if safe.suffix == ".json" else "text/csv"
    return FileResponse(str(safe), media_type=media, filename=safe.name)


@router.post("/exports/open-folder")
def open_export_folder() -> dict[str, Any]:
    """Open the exports folder in the OS file manager (local convenience)."""
    import subprocess
    import sys
    try:
        if sys.platform == "win32":
            subprocess.Popen(["explorer", str(EXPORT_DIR)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(EXPORT_DIR)])
        else:
            subprocess.Popen(["xdg-open", str(EXPORT_DIR)])
        return {"opened": True, "folder": str(EXPORT_DIR)}
    except Exception as exc:
        return {"opened": False, "folder": str(EXPORT_DIR), "error": str(exc)}
