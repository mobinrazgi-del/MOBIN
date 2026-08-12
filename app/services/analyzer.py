"""هماهنگی تحلیل و مدیریت کارهای پس‌زمینه.

هر نشانی که کاربر وارد می‌کند به یک :class:`Job` تبدیل می‌شود که روی نخ کارگر
اجرا می‌شود تا سرور HTTP (و در نتیجه رابط کاربری) هیچ‌وقت قفل نشود. رابط کاربری
مرتب وضعیت کار را می‌پرسد تا پیشرفت مرحله‌به‌مرحله را نشان دهد.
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
    ("parse", "بررسی نشانی"),
    ("channel", "اطلاعات کانال"),
    ("videos", "دریافت ویدیوها"),
    ("process", "پردازش فراداده"),
    ("metrics", "محاسبه شاخص‌ها"),
    ("report", "ساخت گزارش رقابتی"),
    ("save", "ذخیره نتایج"),
]
VIDEO_STEPS = [
    ("parse", "بررسی نشانی"),
    ("video", "جمع‌آوری داده ویدیو"),
    ("metrics", "محاسبه شاخص‌ها"),
    ("save", "ذخیره نتایج"),
]


KIND_LABELS = {"channel": "کانال", "video": "ویدیو",
               "playlist": "پلی‌لیست", "unknown": "ناشناخته"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _wants_channel(kind: URLKind, forced: Optional[str]) -> bool:
    """آیا این کار باید به‌عنوان تحلیل کانال اجرا شود؟

    انتخاب صریح کاربر (دکمه‌های «تحلیل کانال» / «تحلیل ویدیو») بر تشخیص خودکار
    نشانی اولویت دارد.
    """
    if forced == "channel":
        return True
    if forced == "video":
        return False
    return kind in {URLKind.CHANNEL, URLKind.PLAYLIST}


def _channel_url_from_video(video_url_: str, settings: dict[str, Any]) -> str:
    """نشانی کانالِ صاحب یک ویدیو را پیدا می‌کند.

    وقتی کاربر نشانی ویدیو را می‌چسباند اما «تحلیل کانال» را می‌زند، منظورش
    تحلیل کانال سازنده آن ویدیو است.
    """
    info = extractor.fetch_video(video_url_, settings)
    target = info.get("channel_url") or info.get("channel_id")
    if not target:
        raise ExtractionError(
            code="channel_not_found",
            message="کانال صاحب این ویدیو شناسایی نشد.",
            hint="نشانی خود کانال را وارد کنید، یا دکمه «تحلیل ویدیو» را بزنید.",
            technical=f"video={info.get('video_id')!r}")
    if target.startswith("UC"):
        target = f"https://www.youtube.com/channel/{target}"
    return target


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
    """با پیشرفت زنجیره تحلیل، فهرست مراحل یک Job را به‌روز می‌کند."""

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
# زنجیره‌های تحلیل
# ---------------------------------------------------------------------------

def analyze_channel_sync(url: str, settings: dict[str, Any],
                         tracker: Optional[_JobTracker] = None) -> dict[str, Any]:
    """دریافت داده یک کانال، محاسبه شاخص‌ها و ذخیره همه چیز."""
    def step_start(key: str, detail: str = "") -> None:
        if tracker:
            tracker.start(key, detail)

    def step_done(key: str, detail: str = "") -> None:
        if tracker:
            tracker.done(key, detail)

    step_start("channel", "خواندن صفحه کانال…")
    channel, flat_videos = extractor.fetch_channel_listing(
        url, settings,
        on_step=lambda k, d: tracker.detail(k, d) if tracker else None)
    step_done("channel", channel.get("channel_name") or "کانال پیدا شد")

    step_start("videos", f"{len(flat_videos)} ویدیوی اخیر پیدا شد")
    videos = flat_videos
    if settings.get("deep_fetch", True) and flat_videos:
        def on_progress(done: int, total: int) -> None:
            if tracker:
                tracker.detail("videos", f"دریافت اطلاعات کامل {done}/{total}")
        videos = extractor.deep_fetch_videos(flat_videos, settings, on_progress)
    step_done("videos", f"{len(videos)} ویدیو جمع‌آوری شد")

    step_start("process", "بررسی کیفیت و کامل بودن داده‌ها…")
    full = sum(1 for v in videos if v.get("detail_level") == "full")
    failed = [v for v in videos if v.get("fetch_error")]
    if failed:
        log.info("%d ویدیو فراداده کامل نگرفتند: %s", len(failed),
                 {v.get("fetch_error") for v in failed})
    step_done("process",
              f"{full}/{len(videos)} ویدیو با فراداده کامل"
              + (f" · {len(failed)} ناقص" if failed else ""))

    # پر کردن اطلاعات سطح کانال از کامل‌ترین داده ویدیویی موجود.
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

    step_start("metrics", "در حال محاسبه شاخص‌ها…")
    metrics = compute_channel_metrics(channel, videos)
    step_done("metrics", f"{len([k for k in metrics if not k.startswith('_')])} شاخص محاسبه شد")

    step_start("report", "ساخت گزارش رقابتی…")
    metrics["_titles"] = aggregate_title_patterns([v.get("title") for v in videos])
    metrics["_highlights"] = build_highlights(videos)
    step_done("report")

    step_start("save", "ذخیره در پایگاه داده محلی…")
    competitor_id = repo.upsert_competitor(channel, url)
    repo.replace_videos(competitor_id, videos)
    repo.save_metrics(competitor_id, metrics)
    step_done("save")

    repo.log_extraction(url, "channel", "success",
                        f"تحلیل {channel.get('channel_name')} ({len(videos)} ویدیو)")
    return {
        "kind": "channel",
        "competitor_id": competitor_id,
        "channel": channel,
        "video_count": len(videos),
        "metrics_summary": metrics.get("_summary", {}),
    }


def analyze_video_sync(url: str, settings: dict[str, Any],
                       tracker: Optional[_JobTracker] = None) -> dict[str, Any]:
    """دریافت داده یک ویدیو، محاسبه شاخص‌ها و ذخیره آن."""
    def step_start(key: str, detail: str = "") -> None:
        if tracker:
            tracker.start(key, detail)

    def step_done(key: str, detail: str = "") -> None:
        if tracker:
            tracker.done(key, detail)

    step_start("video", "در حال دریافت داده ویدیو…")
    video = extractor.fetch_video(url, settings)
    step_done("video", video.get("title") or "ویدیو دریافت شد")

    step_start("metrics", "در حال محاسبه شاخص‌ها…")
    subs = video.get("subscriber_count")
    metrics = compute_video_metrics(video, subs)
    title = analyze_title(video.get("title"))
    step_done("metrics")

    step_start("save", "ذخیره در پایگاه داده محلی…")
    payload = {**video, "metrics": metrics, "title_analysis": title}
    # اگر آن کانال از قبل دنبال می‌شود، ویدیو به همان رقیب موجود وصل شود.
    competitor_id = None
    if video.get("channel_id"):
        for comp in repo.list_competitors():
            if comp.get("channel_id") == video["channel_id"]:
                competitor_id = comp["id"]
                break
    repo.save_analyzed_video(payload, competitor_id)
    step_done("save")

    repo.log_extraction(url, "video", "success", f"تحلیل ویدیوی {video.get('title')}")
    return {
        "kind": "video",
        "video_id": video.get("video_id"),
        "competitor_id": competitor_id,
        "video": video,
        "metrics_summary": metrics.get("_summary", {}),
        "title_analysis": title,
    }


def _run_job(job: Job, settings: dict[str, Any],
             forced_kind: Optional[str] = None) -> None:
    parsed = parse_youtube_url(job.url)
    as_channel = _wants_channel(parsed.kind, forced_kind)
    job.kind = ("channel" if as_channel else "video") if forced_kind else parsed.kind.value
    steps = CHANNEL_STEPS if as_channel else VIDEO_STEPS
    tracker = _JobTracker(job, steps)
    job.status = "running"
    label = KIND_LABELS.get(job.kind, job.kind)
    tracker.start("parse", f"شناسایی‌شده: {label}")

    try:
        if parsed.kind == URLKind.UNKNOWN:
            raise ExtractionError(
                code="invalid_url",
                message="این نشانی شبیه آدرس کانال یا ویدیوی یوتیوب نیست.",
                hint="نمونه‌ها: https://www.youtube.com/@channelname  یا  "
                     "https://www.youtube.com/watch?v=VIDEOID",
                technical=f"ورودی: {job.url!r}")
        # کاربر روی «تحلیل کانال» زده اما نشانی یک ویدیو است: به کانال همان ویدیو می‌رویم.
        target = parsed.normalized
        if forced_kind == "channel" and parsed.kind == URLKind.VIDEO:
            tracker.detail("parse", "یافتن کانالِ این ویدیو…")
            target = _channel_url_from_video(parsed.normalized, settings)
        tracker.done("parse", f"شناسایی‌شده: {label}")

        if as_channel:
            job.result = analyze_channel_sync(target, settings, tracker)
        else:
            job.result = analyze_video_sync(parsed.normalized, settings, tracker)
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
        log.exception("خطای پیش‌بینی‌نشده در تحلیل")
        friendly = ExtractionError(
            code="internal_error",
            message="هنگام تحلیل این نشانی مشکلی پیش آمد.",
            hint="برای دیدن خطای خام «جزئیات فنی» را باز کنید و دوباره تلاش کنید.",
            technical=f"{type(exc).__name__}: {exc}")
        job.status = "failed"
        job.error = friendly.to_dict()
        for step in job.steps:
            if step.status == "active":
                step.status = "failed"
        repo.log_extraction(job.url, job.kind, "error", friendly.message, friendly.technical)
    finally:
        job.finished_at = _now()


def start_analysis(url: str, kind: Optional[str] = None) -> Job:
    """ساخت یک کار و اجرای آن روی نخ پس‌زمینه.

    ``kind`` انتخاب صریح کاربر است (``"channel"`` یا ``"video"``). اگر داده نشود،
    نوع از روی خود نشانی تشخیص داده می‌شود. کار روی نخ جداگانه اجرا می‌شود تا
    سرور و مرورگر در طول تحلیل‌های طولانی قفل نشوند.
    """
    settings = repo.get_settings()
    job = Job(id=uuid.uuid4().hex[:12], url=(url or "").strip(), created_at=_now())
    parsed = parse_youtube_url(job.url)
    as_channel = _wants_channel(parsed.kind, kind)
    job.kind = ("channel" if as_channel else "video") if kind else parsed.kind.value
    job.steps = [JobStep(key=k, label=lbl) for k, lbl in
                 (CHANNEL_STEPS if as_channel else VIDEO_STEPS)]
    _register(job)
    thread = threading.Thread(target=_run_job, args=(job, settings, kind),
                              daemon=True, name=f"analyze-{job.id}")
    thread.start()
    return job


# ---------------------------------------------------------------------------
# مدل‌های خواندنی که API از آن‌ها استفاده می‌کند
# ---------------------------------------------------------------------------

def build_highlights(videos: list[dict[str, Any]]) -> dict[str, Any]:
    """بهترین/بدترین ویدیوها و مقایسه شورتز با ویدیوی بلند.

    این تابع فقط از داده‌ای که واقعاً دریافت شده استفاده می‌کند. اگر ویدیویی
    تعداد بازدید نداشته باشد از رتبه‌بندی کنار گذاشته می‌شود، نه اینکه صفر
    فرض شود. اگر هیچ داده‌ای نباشد ``None`` برمی‌گردد تا رابط کاربری
    «نامشخص» نشان دهد.
    """
    def slim(video: dict[str, Any]) -> dict[str, Any]:
        return {
            "video_id": video.get("video_id"),
            "title": video.get("title"),
            "url": video.get("url"),
            "thumbnail_url": video.get("thumbnail_url"),
            "view_count": video.get("view_count"),
            "like_count": video.get("like_count"),
            "comment_count": video.get("comment_count"),
            "views_per_day": video.get("views_per_day"),
            "upload_date": video.get("upload_date"),
            "duration": video.get("duration"),
            "is_short": bool(video.get("is_short")),
        }

    scored = [v for v in videos if isinstance(v.get("view_count"), int)]
    by_views = sorted(scored, key=lambda v: v["view_count"], reverse=True)

    def avg_views(rows: list[dict[str, Any]]) -> Optional[float]:
        vals = [r["view_count"] for r in rows if isinstance(r.get("view_count"), int)]
        return round(sum(vals) / len(vals), 1) if vals else None

    shorts = [v for v in videos if v.get("is_short")]
    longform = [v for v in videos if not v.get("is_short")]

    # تعداد انتشار در هر ماه، برای نمودار تناوب انتشار.
    cadence: dict[str, int] = {}
    for video in videos:
        iso = video.get("upload_date")
        if isinstance(iso, str) and len(iso) >= 7:
            cadence[iso[:7]] = cadence.get(iso[:7], 0) + 1

    # «کم‌بازده‌ترین‌ها» فقط وقتی نشان داده می‌شود که با «برترین‌ها» هم‌پوشانی نداشته
    # باشد؛ در کانالی با ۵ ویدیو، هر دو فهرست یکی می‌شوند و ارزشی ندارند.
    worst_n = max(0, min(5, len(by_views) - 5))
    return {
        "best": [slim(v) for v in by_views[:5]],
        "worst": [slim(v) for v in reversed(by_views[-worst_n:])] if worst_n else [],
        "shorts_vs_long": {
            "shorts_count": len(shorts),
            "longform_count": len(longform),
            "shorts_avg_views": avg_views(shorts),
            "longform_avg_views": avg_views(longform),
        },
        "cadence": [{"month": m, "count": c} for m, c in sorted(cadence.items())],
        "ranked_videos": len(scored),
    }


def build_competitor_view(competitor_id: int) -> Optional[dict[str, Any]]:
    """گردآوری همه چیزی که صفحه جزئیات رقیب لازم دارد."""
    competitor = repo.get_competitor(competitor_id)
    if not competitor:
        return None
    videos = repo.get_videos(competitor_id)
    metrics = repo.latest_metrics(competitor_id)
    if not metrics and videos:
        metrics = compute_channel_metrics(competitor.get("raw", {}) or competitor, videos)
        repo.save_metrics(competitor_id, metrics)

    # رقبایی که پیش از افزوده‌شدن بخش «برترین/ضعیف‌ترین» تحلیل شده‌اند این بخش را
    # ندارند؛ بدون نیاز به تحلیل دوباره، همین‌جا از روی ویدیوهای ذخیره‌شده ساخته می‌شود.
    if metrics is not None and videos and not metrics.get("_highlights"):
        metrics["_highlights"] = build_highlights(videos)
    if metrics is not None and videos and not metrics.get("_titles"):
        metrics["_titles"] = aggregate_title_patterns([v.get("title") for v in videos])

    settings = repo.get_settings()
    from app.services.revenue import compute_revenue  # ایمپورت محلی برای جلوگیری از وابستگی حلقوی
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
    """نمای جزئیات یک ویدیو، از مجموعه ویدیوهای کانال یا از تحلیل مستقیم."""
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
