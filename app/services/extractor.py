"""yt-dlp extraction layer.

This is the *only* module that talks to YouTube. It uses the yt-dlp Python API
when the package is importable and otherwise shells out to a ``yt-dlp``
executable, so the app works whether yt-dlp was pip-installed or installed as a
standalone binary (common on Windows).

No HTML scraping, no login, no cookies, no downloads - metadata only.
"""
from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Optional

from app.config import YTDLP_BASE_OPTS
from app.models.schemas import ExtractionError
from app.utils.formatting import (best_thumbnail, days_since, parse_upload_date,
                                  safe_div, to_int)
from app.utils.urls import channel_tab_url, thumbnail_url, video_url

log = logging.getLogger(__name__)

try:  # pragma: no cover - depends on environment
    import yt_dlp
    from yt_dlp.utils import DownloadError, ExtractorError
    HAS_YTDLP_MODULE = True
except Exception:  # pragma: no cover
    yt_dlp = None
    DownloadError = ExtractorError = Exception
    HAS_YTDLP_MODULE = False


# ---------------------------------------------------------------------------
# Error translation
# ---------------------------------------------------------------------------
_ERROR_PATTERNS: list[tuple[str, str, str, str]] = [
    (r"private video|this video is private", "private",
     "This video is private, so YouTube does not expose its data.",
     "Only public videos can be analyzed."),
    (r"video unavailable|has been removed|no longer available|been terminated", "unavailable",
     "This video or channel is unavailable (removed, deleted or region-blocked).",
     "Check the URL in a browser to confirm it still exists."),
    (r"age.?restricted|sign in to confirm your age|inappropriate for some users", "age_restricted",
     "This video is age-restricted, so YouTube requires a signed-in account.",
     "This app never signs in, so age-restricted videos cannot be analyzed."),
    (r"sign in to confirm you.?re not a bot|confirm you are not a bot", "bot_check",
     "YouTube asked for a bot check on this request.",
     "Wait a few minutes and try again, or reduce the number of videos in Settings."),
    (r"http error 429|too many requests|rate.?limit", "rate_limited",
     "YouTube is rate-limiting this computer after too many requests.",
     "Wait several minutes, then analyze fewer videos at a time."),
    (r"members.?only|join this channel", "members_only",
     "This content is members-only and not publicly available.", ""),
    (r"is not available in your country|blocked it in your country|geo.?restrict", "geo_blocked",
     "This content is blocked in your country.", ""),
    (r"unable to download webpage|urlopen error|temporary failure in name resolution|"
     r"getaddrinfo|connection reset|timed out|ssl|network is unreachable|connection refused",
     "network",
     "Could not reach YouTube. This looks like a network or firewall problem.",
     "Check your internet connection, VPN or firewall, then try again."),
    (r"does not have a .*tab|this channel does not have", "no_tab",
     "That channel tab does not exist (the channel may have no uploads of that type).", ""),
    (r"unsupported url|unable to extract|not a valid url", "unsupported",
     "yt-dlp could not recognise that URL as YouTube content.",
     "Paste a channel URL (youtube.com/@name) or a video URL (youtube.com/watch?v=...)."),
    (r"premieres in|this live event will begin", "premiere",
     "This is a scheduled premiere or upcoming live stream with no statistics yet.", ""),
]


def translate_error(exc: Exception, url: str = "") -> ExtractionError:
    """Turn a raw yt-dlp exception into a friendly, actionable message."""
    raw = str(exc)
    lowered = raw.lower()
    for pattern, code, message, hint in _ERROR_PATTERNS:
        if re.search(pattern, lowered):
            return ExtractionError(code=code, message=message, hint=hint, technical=raw)
    return ExtractionError(
        code="extraction_failed",
        message="YouTube extraction failed for this URL.",
        hint="Try again in a moment. If it keeps failing, update yt-dlp from the "
             "System Status page instructions.",
        technical=raw,
    )


# ---------------------------------------------------------------------------
# Low level runners
# ---------------------------------------------------------------------------

def _find_ytdlp_binary() -> Optional[str]:
    return shutil.which("yt-dlp") or shutil.which("yt-dlp.exe")


def _run_cli(url: str, extra_args: list[str], timeout: int) -> dict[str, Any]:
    """Fallback path: call the yt-dlp executable and parse its JSON output."""
    binary = _find_ytdlp_binary()
    if not binary:
        raise ExtractionError(
            code="ytdlp_missing",
            message="yt-dlp was not found on this computer.",
            hint="Install it with:  pip install -U yt-dlp",
        )
    cmd = [binary, "-J", "--no-warnings", "--ignore-config", *extra_args, url]
    creation = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          creationflags=creation)
    if proc.returncode != 0 and not proc.stdout.strip():
        raise translate_error(RuntimeError(proc.stderr.strip() or "yt-dlp failed"), url)
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise translate_error(RuntimeError(f"Malformed yt-dlp output: {exc}"), url) from exc


class _QuietLogger:
    """Routes yt-dlp's own output into our log instead of the user's console.

    Without this, yt-dlp prints raw ERROR lines to stderr, which would clutter
    the console window that run.bat keeps open.
    """

    def debug(self, msg: str) -> None:
        log.debug("yt-dlp: %s", msg)

    def info(self, msg: str) -> None:
        log.debug("yt-dlp: %s", msg)

    def warning(self, msg: str) -> None:
        log.debug("yt-dlp warning: %s", msg)

    def error(self, msg: str) -> None:
        log.debug("yt-dlp error: %s", msg)


def _extract(url: str, opts: dict[str, Any], timeout: int = 120) -> dict[str, Any]:
    """Run one extraction and return the info dict."""
    merged = {**YTDLP_BASE_OPTS, "logger": _QuietLogger(), **opts}
    if HAS_YTDLP_MODULE:
        try:
            with yt_dlp.YoutubeDL(merged) as ydl:
                info = ydl.extract_info(url, download=False)
            if info is None:
                raise ExtractionError(
                    code="no_data",
                    message="YouTube returned no data for this URL.",
                    hint="The content may be private, deleted or region-blocked.",
                )
            return ydl.sanitize_info(info) if hasattr(ydl, "sanitize_info") else info
        except ExtractionError:
            raise
        except Exception as exc:  # DownloadError, ExtractorError, network errors
            raise translate_error(exc, url) from exc
    # CLI fallback
    args: list[str] = []
    if merged.get("extract_flat"):
        args.append("--flat-playlist")
    if merged.get("playlistend"):
        args += ["--playlist-end", str(merged["playlistend"])]
    args += ["--socket-timeout", str(merged.get("socket_timeout", 30))]
    return _run_cli(url, args, timeout)


# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------

def _is_short(info: dict[str, Any], duration: Optional[int], max_dur: int) -> bool:
    url = (info.get("webpage_url") or info.get("url") or "")
    if "/shorts/" in url:
        return True
    if info.get("_yca_from_shorts_tab"):
        return True
    if duration is not None and duration <= max_dur:
        return True
    return False


def normalize_video(info: dict[str, Any], shorts_max_duration: int = 60,
                    detail_level: str = "full") -> dict[str, Any]:
    """Map a yt-dlp video info dict onto our stable internal shape.

    Missing fields stay ``None`` - they are rendered as "N/A" by the UI and are
    never guessed at.
    """
    vid = info.get("id") or info.get("video_id")
    iso_date, ts = parse_upload_date(info)
    duration = to_int(info.get("duration"))
    views = to_int(info.get("view_count"))
    days = days_since(ts, iso_date)
    vpd = safe_div(views, days) if views is not None and days else None

    categories = info.get("categories")
    if isinstance(categories, str):
        categories = [categories]
    tags = info.get("tags")
    if isinstance(tags, str):
        tags = [tags]

    live_status = info.get("live_status")
    if not live_status and info.get("is_live"):
        live_status = "is_live"

    return {
        "video_id": vid,
        "title": info.get("title") or info.get("fulltitle"),
        "url": info.get("webpage_url") or (video_url(vid) if vid else None),
        "upload_date": iso_date,
        "timestamp": ts,
        "duration": duration,
        "view_count": views,
        "like_count": to_int(info.get("like_count")),
        "comment_count": to_int(info.get("comment_count")),
        "thumbnail_url": best_thumbnail(info) or (thumbnail_url(vid) if vid else None),
        "channel_name": info.get("channel") or info.get("uploader"),
        "channel_id": info.get("channel_id") or info.get("uploader_id"),
        "channel_url": info.get("channel_url") or info.get("uploader_url"),
        "description": info.get("description"),
        "tags": tags if isinstance(tags, list) else [],
        "categories": categories if isinstance(categories, list) else [],
        "is_short": _is_short(info, duration, shorts_max_duration),
        "live_status": live_status,
        "availability": info.get("availability"),
        "age_limit": to_int(info.get("age_limit")),
        "views_per_day": round(vpd, 2) if vpd is not None else None,
        "detail_level": detail_level,
        "subscriber_count": to_int(info.get("channel_follower_count")),
    }


def normalize_channel(info: dict[str, Any]) -> dict[str, Any]:
    """Extract channel-level fields from a channel/playlist info dict."""
    channel_id = info.get("channel_id") or info.get("uploader_id") or info.get("id")
    if isinstance(channel_id, str) and channel_id.startswith("@"):
        channel_id = info.get("channel_id")
    channel_url = info.get("channel_url") or info.get("uploader_url") or info.get("webpage_url")
    handle = None
    for candidate in (info.get("uploader_id"), info.get("channel_url"), info.get("webpage_url")):
        if isinstance(candidate, str) and "@" in candidate:
            match = re.search(r"@([A-Za-z0-9._-]+)", candidate)
            if match:
                handle = "@" + match.group(1)
                break

    avatar = None
    banner = None
    thumbs = info.get("thumbnails")
    if isinstance(thumbs, list):
        for t in thumbs:
            if not isinstance(t, dict) or not t.get("url"):
                continue
            tid = str(t.get("id") or "")
            if tid.startswith("avatar"):
                avatar = t["url"]
            elif tid.startswith("banner") and not banner:
                banner = t["url"]
        if avatar is None:
            square = [t for t in thumbs if isinstance(t, dict) and t.get("url")
                      and to_int(t.get("width")) and to_int(t.get("height"))
                      and abs((to_int(t["width"]) or 0) - (to_int(t["height"]) or 0)) <= 2]
            if square:
                avatar = max(square, key=lambda t: to_int(t.get("width")) or 0)["url"]

    name = info.get("channel") or info.get("uploader") or info.get("title")
    if isinstance(name, str):
        # yt-dlp titles channel tabs like "Name - Videos"
        name = re.sub(r"\s+-\s+(Videos|Shorts|Live|Streams|Playlists|Home)$", "", name).strip()

    return {
        "channel_id": channel_id,
        "channel_name": name,
        "channel_url": channel_url,
        "handle": handle,
        "description": info.get("description"),
        "avatar_url": avatar,
        "banner_url": banner,
        "subscriber_count": to_int(info.get("channel_follower_count")),
        "total_views": to_int(info.get("view_count")),
        "video_count": to_int(info.get("playlist_count")) or to_int(info.get("channel_video_count")),
        "created_date": None,      # yt-dlp does not expose channel creation date
        "country": info.get("channel_country") or info.get("country"),
        "is_verified": 1 if info.get("channel_is_verified") else None,
        "tags": info.get("tags") if isinstance(info.get("tags"), list) else [],
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fetch_video(url: str, settings: dict[str, Any]) -> dict[str, Any]:
    """Full metadata for a single video."""
    opts = {
        "socket_timeout": settings.get("socket_timeout", 30),
        "retries": settings.get("retries", 2),
        "extractor_args": {"youtube": {"player_skip": ["configs"]}},
    }
    info = _extract(url, opts)
    if info.get("_type") in {"playlist", "multi_video"}:
        entries = [e for e in (info.get("entries") or []) if e]
        if not entries:
            raise ExtractionError("no_data", "No video found at that URL.")
        info = entries[0]
    return normalize_video(info, settings.get("shorts_max_duration", 60), "full")


def fetch_channel_listing(url: str, settings: dict[str, Any],
                          on_step: Optional[Callable[[str, str], None]] = None
                          ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Channel metadata plus a flat list of recent uploads.

    A "flat" listing is fast but only carries titles, ids, durations and view
    counts. Likes/comments/exact dates require the per-video deep fetch below.
    """
    max_videos = int(settings.get("max_videos", 30))
    notify = on_step or (lambda *_: None)

    videos_url = channel_tab_url(url, "videos")
    opts = {
        "extract_flat": "in_playlist",
        "playlistend": max_videos,
        "socket_timeout": settings.get("socket_timeout", 30),
        "retries": settings.get("retries", 2),
    }

    notify("channel", "Reading channel page...")
    try:
        info = _extract(videos_url, opts)
    except ExtractionError as exc:
        if exc.code in {"no_tab", "unsupported", "no_data"}:
            info = _extract(url, opts)  # some channels resolve only at the root
        else:
            raise

    channel = normalize_channel(info)
    entries = [e for e in (info.get("entries") or []) if isinstance(e, dict)]
    # A channel root URL returns tabs-as-playlists; drill into the first one.
    if entries and all(e.get("_type") == "playlist" for e in entries[:1]):
        nested = entries[0].get("entries")
        if isinstance(nested, list) and nested:
            entries = [e for e in nested if isinstance(e, dict)]

    shorts_ids: set[str] = set()
    if settings.get("include_shorts_tab", True):
        notify("channel", "Checking Shorts tab...")
        try:
            shorts_info = _extract(channel_tab_url(url, "shorts"),
                                   {**opts, "playlistend": max_videos})
            for e in (shorts_info.get("entries") or []):
                if isinstance(e, dict) and e.get("id"):
                    shorts_ids.add(e["id"])
        except ExtractionError as exc:
            log.info("Shorts tab unavailable: %s", exc.code)

    videos: list[dict[str, Any]] = []
    for entry in entries[:max_videos]:
        if entry.get("id") in shorts_ids:
            entry["_yca_from_shorts_tab"] = True
        video = normalize_video(entry, settings.get("shorts_max_duration", 60), "flat")
        if video.get("video_id"):
            videos.append(video)

    if channel.get("video_count") is None:
        channel["video_count"] = to_int(info.get("playlist_count"))
    return channel, videos


def deep_fetch_videos(videos: list[dict[str, Any]], settings: dict[str, Any],
                      on_progress: Optional[Callable[[int, int], None]] = None
                      ) -> list[dict[str, Any]]:
    """Fetch full metadata for each video in parallel, merging into the flat rows.

    Individual failures are tolerated: the flat data is kept and the video is
    marked so the UI can show N/A for the fields that could not be retrieved.
    """
    if not videos:
        return []
    workers = max(1, min(int(settings.get("deep_workers", 4)), 8))
    total = len(videos)
    done = 0
    results: dict[str, dict[str, Any]] = {}

    def work(video: dict[str, Any]) -> tuple[str, Optional[dict[str, Any]], str]:
        vid = video["video_id"]
        try:
            full = fetch_video(video.get("url") or video_url(vid), settings)
            return vid, full, ""
        except ExtractionError as exc:
            return vid, None, exc.code
        except Exception as exc:  # pragma: no cover - defensive
            return vid, None, str(exc)[:200]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, v) for v in videos]
        for future in as_completed(futures):
            vid, full, err = future.result()
            results[vid] = {"full": full, "error": err}
            done += 1
            if on_progress:
                on_progress(done, total)

    merged: list[dict[str, Any]] = []
    for video in videos:
        entry = results.get(video["video_id"], {})
        full = entry.get("full")
        if full:
            combined = {**video, **{k: v for k, v in full.items() if v is not None}}
            combined["is_short"] = video.get("is_short") or full.get("is_short")
            combined["detail_level"] = "full"
            merged.append(combined)
        else:
            video = dict(video)
            video["detail_level"] = "flat"
            video["fetch_error"] = entry.get("error") or "unknown"
            merged.append(video)
    return merged
