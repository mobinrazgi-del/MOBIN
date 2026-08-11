"""Analysis orchestration and background job management.

A pasted URL becomes a :class:`Job` that runs on a worker thread so the HTTP
server (and therefore the UI) never blocks. The frontend polls the job for
step-by-step progress.
"""
from __future__ import annotations

import logging
import threading
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any, Optional

from app.database import repository as repo
from app.models.schemas import ExtractionError, Job, JobStep, URLKind
from app.services import extractor
from app.services.metrics import compute_channel_metrics, compute_video_metrics
from app.services.title_analyzer import aggregate_title_patterns, analyze_title
from app.utils.urls import parse_youtube_url

log = logging.getLogger(__name__)

_JOBS: "OrderedDict[str, Job]" = OrderedDict()
_JOBS_LOCK = threading.Lock()
_MAX_JOBS = 60

CHANNEL_STEPS = [
    ("parse", "Analyzing URL"),
    ("channel", "Detecting channel"),
    ("videos", "Collecting video data"),
    ("metrics", "Calculating metrics"),
    ("save", "Saving results"),
]
VIDEO_STEPS = [
    ("parse", "Analyzing URL"),
    ("video", "Collecting video data"),
    ("metrics", "Calculating metrics"),
    ("save", "Saving results"),
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _register(job: Job) -> None:
    with _JOBS_LOCK:
        _JOBS[job.id] = job
        while len(_JOBS) > _MAX_JOBS:
            _JOBS.popitem(last=False)


def get_job(job_id: str) -> Optional[Job]:
    with _JOBS_LOCK:
        return _JOBS.get(job_id)


def list_jobs(limit: int = 10) -> list[dict[str, Any]]:
    with _JOBS_LOCK:
        jobs = list(_JOBS.values())[-limit:]
    return [j.to_dict() for j in reversed(jobs)]


class _JobTracker:
    """Mutates a Job's step list as the pipeline advances."""

    def __init__(self, job: Job, steps: list[tuple[str, str]]):
        self.job = job
        job.steps = [JobStep(key=k, label=lbl) for k, lbl in steps]

    def start(self, key: str, detail: str = "") -> None:
        for step in self.job.steps:
            if step.key == key:
                step.status = "active"
                step.detail = detail
        self._progress()

    def detail(self, key: str, detail: str) -> None:
        for step in self.job.steps:
            if step.key == key:
                step.detail = detail

    def done(self, key: str, detail: str = "") -> None:
        for step in self.job.steps:
            if step.key == key:
                step.status = "done"
                if detail:
                    step.detail = detail
        self._progress()

    def fail(self, key: str, detail: str = "") -> None:
        for step in self.job.steps:
            if step.key == key:
                step.status = "failed"
                step.detail = detail

    def _progress(self) -> None:
        total = len(self.job.steps) or 1
        completed = sum(1 for s in self.job.steps if s.status == "done")
        active = 0.5 if any(s.status == "active" for s in self.job.steps) else 0
        self.job.progress = min((completed + active) / total, 1.0)


# ---------------------------------------------------------------------------
# Pipelines
# ---------------------------------------------------------------------------

def analyze_channel_sync(url: str, settings: dict[str, Any],
                         tracker: Optional[_JobTracker] = None) -> dict[str, Any]:
    """Extract a channel, compute metrics and persist everything."""
    def step_start(key: str, detail: str = "") -> None:
        if tracker:
            tracker.start(key, detail)

    def step_done(key: str, detail: str = "") -> None:
        if tracker:
            tracker.done(key, detail)

    step_start("channel", "Reading channel page...")
    channel, flat_videos = extractor.fetch_channel_listing(
        url, settings,
        on_step=lambda k, d: tracker.detail(k, d) if tracker else None)
    step_done("channel", channel.get("channel_name") or "Channel found")

    step_start("videos", f"Found {len(flat_videos)} recent uploads")
    videos = flat_videos
    if settings.get("deep_fetch", True) and flat_videos:
        def on_progress(done: int, total: int) -> None:
            if tracker:
                tracker.detail("videos", f"Collecting full data {done}/{total}")
        videos = extractor.deep_fetch_videos(flat_videos, settings, on_progress)
    step_done("videos", f"{len(videos)} videos collected")

    # Backfill channel-level facts from the richest video payload available.
    if channel.get("subscriber_count") is None:
        for v in videos:
            if v.get("subscriber_count"):
                channel["subscriber_count"] = v["subscriber_count"]
                break
    if not channel.get("channel_id"):
        for v in videos:
            if v.get("channel_id"):
                channel["channel_id"] = v["channel_id"]
                break
    if not channel.get("channel_name"):
        for v in videos:
            if v.get("channel_name"):
                channel["channel_name"] = v["channel_name"]
                break

    step_start("metrics", "Calculating metrics...")
    metrics = compute_channel_metrics(channel, videos)
    titles = aggregate_title_patterns([v.get("title") for v in videos])
    metrics["_titles"] = titles
    step_done("metrics")

    step_start("save", "Saving to local database...")
    competitor_id = repo.upsert_competitor(channel, url)
    repo.replace_videos(competitor_id, videos)
    repo.save_metrics(competitor_id, metrics)
    step_done("save")

    repo.log_extraction(url, "channel", "success",
                        f"Analyzed {channel.get('channel_name')} ({len(videos)} videos)")
    return {
        "kind": "channel",
        "competitor_id": competitor_id,
        "channel": channel,
        "video_count": len(videos),
        "metrics_summary": metrics.get("_summary", {}),
    }


def analyze_video_sync(url: str, settings: dict[str, Any],
                       tracker: Optional[_JobTracker] = None) -> dict[str, Any]:
    """Extract a single video, compute metrics and persist it."""
    def step_start(key: str, detail: str = "") -> None:
        if tracker:
            tracker.start(key, detail)

    def step_done(key: str, detail: str = "") -> None:
        if tracker:
            tracker.done(key, detail)

    step_start("video", "Collecting video data...")
    video = extractor.fetch_video(url, settings)
    step_done("video", video.get("title") or "Video collected")

    step_start("metrics", "Calculating metrics...")
    subs = video.get("subscriber_count")
    metrics = compute_video_metrics(video, subs)
    title = analyze_title(video.get("title"))
    step_done("metrics")

    step_start("save", "Saving to local database...")
    payload = {**video, "metrics": metrics, "title_analysis": title}
    # Attach to an existing competitor when we already track that channel.
    competitor_id = None
    if video.get("channel_id"):
        for comp in repo.list_competitors():
            if comp.get("channel_id") == video["channel_id"]:
                competitor_id = comp["id"]
                break
    repo.save_analyzed_video(payload, competitor_id)
    step_done("save")

    repo.log_extraction(url, "video", "success", f"Analyzed video {video.get('title')}")
    return {
        "kind": "video",
        "video_id": video.get("video_id"),
        "competitor_id": competitor_id,
        "video": video,
        "metrics_summary": metrics.get("_summary", {}),
        "title_analysis": title,
    }


def _run_job(job: Job, settings: dict[str, Any]) -> None:
    parsed = parse_youtube_url(job.url)
    job.kind = parsed.kind.value
    steps = CHANNEL_STEPS if parsed.kind in {URLKind.CHANNEL, URLKind.PLAYLIST} else VIDEO_STEPS
    tracker = _JobTracker(job, steps)
    job.status = "running"
    tracker.start("parse", f"Detected: {parsed.kind.value}")

    try:
        if parsed.kind == URLKind.UNKNOWN:
            raise ExtractionError(
                code="invalid_url",
                message="That does not look like a YouTube channel or video URL.",
                hint="Examples: https://www.youtube.com/@channelname  or  "
                     "https://www.youtube.com/watch?v=VIDEOID",
                technical=f"Input: {job.url!r}")
        tracker.done("parse", f"Detected: {parsed.kind.value}")

        if parsed.kind == URLKind.VIDEO:
            job.result = analyze_video_sync(parsed.normalized, settings, tracker)
        else:
            job.result = analyze_channel_sync(parsed.normalized, settings, tracker)
        job.status = "done"
        job.progress = 1.0
    except ExtractionError as exc:
        job.status = "failed"
        job.error = exc.to_dict()
        for step in job.steps:
            if step.status == "active":
                step.status = "failed"
                step.detail = exc.message
        repo.log_extraction(job.url, job.kind, "error", exc.message, exc.technical)
    except Exception as exc:  # pragma: no cover - safety net
        log.exception("Unexpected analysis failure")
        friendly = ExtractionError(
            code="internal_error",
            message="Something went wrong while analyzing this URL.",
            hint="Open Technical details for the raw error, then try again.",
            technical=f"{type(exc).__name__}: {exc}")
        job.status = "failed"
        job.error = friendly.to_dict()
        for step in job.steps:
            if step.status == "active":
                step.status = "failed"
        repo.log_extraction(job.url, job.kind, "error", friendly.message, friendly.technical)
    finally:
        job.finished_at = _now()


def start_analysis(url: str) -> Job:
    """Create a job and run it on a background thread."""
    settings = repo.get_settings()
    job = Job(id=uuid.uuid4().hex[:12], url=(url or "").strip(), created_at=_now())
    parsed = parse_youtube_url(job.url)
    job.kind = parsed.kind.value
    job.steps = [JobStep(key=k, label=lbl) for k, lbl in
                 (CHANNEL_STEPS if parsed.kind in {URLKind.CHANNEL, URLKind.PLAYLIST}
                  else VIDEO_STEPS)]
    _register(job)
    thread = threading.Thread(target=_run_job, args=(job, settings),
                              daemon=True, name=f"analyze-{job.id}")
    thread.start()
    return job


# ---------------------------------------------------------------------------
# Read models used by the API
# ---------------------------------------------------------------------------

def build_competitor_view(competitor_id: int) -> Optional[dict[str, Any]]:
    """Assemble everything the competitor detail page needs."""
    competitor = repo.get_competitor(competitor_id)
    if not competitor:
        return None
    videos = repo.get_videos(competitor_id)
    metrics = repo.latest_metrics(competitor_id)
    if not metrics and videos:
        metrics = compute_channel_metrics(competitor.get("raw", {}) or competitor, videos)
        repo.save_metrics(competitor_id, metrics)

    settings = repo.get_settings()
    from app.services.revenue import compute_revenue  # local import avoids cycle
    revenue = compute_revenue(competitor, metrics.get("_summary", {}), settings)

    for video in videos:
        video["title_analysis_short"] = [
            p["label"] for p in analyze_title(video.get("title")).get("patterns", [])[:4]
        ]
    return {
        "competitor": competitor,
        "videos": videos,
        "metrics": metrics,
        "revenue": revenue,
        "settings": settings,
    }


def build_video_view(video_id: str, competitor_id: Optional[int] = None
                     ) -> Optional[dict[str, Any]]:
    """Detail view for one video, from either the channel set or a direct analysis."""
    video = None
    if competitor_id:
        video = repo.get_video(competitor_id, video_id)
    if video is None:
        video = repo.find_video_anywhere(video_id)
    stored = repo.get_analyzed_video(video_id)
    if video is None and stored:
        video = stored.get("raw", {})
        competitor_id = stored.get("competitor_id")
    if video is None:
        return None

    competitor = repo.get_competitor(video.get("competitor_id") or competitor_id or 0)
    subs = competitor.get("subscriber_count") if competitor else video.get("subscriber_count")
    metrics = compute_video_metrics(video, subs)
    title = analyze_title(video.get("title"))
    return {
        "video": video,
        "competitor": competitor,
        "metrics": metrics,
        "title_analysis": title,
    }
