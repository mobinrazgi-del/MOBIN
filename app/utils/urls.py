"""تجزیه و یکسان‌سازی نشانی‌های یوتیوب (بدون هیچ دسترسی شبکه‌ای)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import parse_qs, urlparse

from app.models.schemas import URLKind

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")

_CHANNEL_TABS = {"videos", "shorts", "streams", "live", "playlists",
                 "community", "about", "featured", "posts", "releases", "podcasts"}


@dataclass
class ParsedURL:
    kind: URLKind
    normalized: str          # نشانی استاندارد برای تحویل به yt-dlp
    video_id: Optional[str] = None
    channel_id: Optional[str] = None
    handle: Optional[str] = None
    playlist_id: Optional[str] = None
    raw: str = ""

    def to_dict(self) -> dict:
        return {
            "kind": self.kind.value,
            "normalized": self.normalized,
            "video_id": self.video_id,
            "channel_id": self.channel_id,
            "handle": self.handle,
            "playlist_id": self.playlist_id,
            "raw": self.raw,
        }


def _clean(raw: str) -> str:
    text = (raw or "").strip().strip("<>\"'")
    if not text:
        return ""
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", text):
        # ورودی‌های ساده: «@نام‌کاربری»، «youtube.com/...» یا شناسه خام ویدیو.
        if text.startswith("@") or _VIDEO_ID_RE.match(text) or _CHANNEL_ID_RE.match(text):
            return text
        text = "https://" + text
    return text


def parse_youtube_url(raw: str) -> ParsedURL:
    """تشخیص اینکه متن واردشده کاربر، نشانی کانال است یا ویدیو یا پلی‌لیست.

    نشانی کامل، لینک کوتاه، نام کاربری ساده (``@name``)، شناسه خام ویدیو و شناسه
    خام کانال را می‌پذیرد. ورودی ناشناخته ``URLKind.UNKNOWN`` برمی‌گرداند.
    """
    text = _clean(raw)
    if not text:
        return ParsedURL(URLKind.UNKNOWN, "", raw=raw)

    # --- شکل‌های ساده ------------------------------------------------------
    if text.startswith("@") and "/" not in text:
        handle = text.split("?")[0]
        return ParsedURL(URLKind.CHANNEL, f"https://www.youtube.com/{handle}",
                         handle=handle, raw=raw)
    if _CHANNEL_ID_RE.match(text):
        return ParsedURL(URLKind.CHANNEL, f"https://www.youtube.com/channel/{text}",
                         channel_id=text, raw=raw)
    if _VIDEO_ID_RE.match(text) and not text.startswith("http"):
        return ParsedURL(URLKind.VIDEO, f"https://www.youtube.com/watch?v={text}",
                         video_id=text, raw=raw)

    parsed = urlparse(text)
    host = (parsed.netloc or "").lower().split(":")[0]
    host = host[4:] if host.startswith("www.") else host
    path = (parsed.path or "").rstrip("/")
    parts = [p for p in path.split("/") if p]
    query = parse_qs(parsed.query or "")

    if host not in {"youtube.com", "m.youtube.com", "music.youtube.com",
                    "youtu.be", "youtube-nocookie.com"}:
        return ParsedURL(URLKind.UNKNOWN, text, raw=raw)

    # --- youtu.be/<id> ----------------------------------------------------
    if host == "youtu.be":
        if parts and _VIDEO_ID_RE.match(parts[0]):
            return ParsedURL(URLKind.VIDEO,
                             f"https://www.youtube.com/watch?v={parts[0]}",
                             video_id=parts[0], raw=raw)
        return ParsedURL(URLKind.UNKNOWN, text, raw=raw)

    # --- پلی‌لیست ----------------------------------------------------------
    list_id = (query.get("list") or [None])[0]
    if parts and parts[0] == "playlist" and list_id:
        return ParsedURL(URLKind.PLAYLIST,
                         f"https://www.youtube.com/playlist?list={list_id}",
                         playlist_id=list_id, raw=raw)

    # --- watch / shorts / live / embed -> ویدیو ---------------------------
    if parts and parts[0] == "watch":
        vid = (query.get("v") or [None])[0]
        if vid and _VIDEO_ID_RE.match(vid):
            return ParsedURL(URLKind.VIDEO, f"https://www.youtube.com/watch?v={vid}",
                             video_id=vid, playlist_id=list_id, raw=raw)
    if len(parts) >= 2 and parts[0] in {"shorts", "live", "embed", "v"}:
        vid = parts[1]
        if _VIDEO_ID_RE.match(vid):
            return ParsedURL(URLKind.VIDEO, f"https://www.youtube.com/watch?v={vid}",
                             video_id=vid, raw=raw)

    # --- شکل‌های کانال -----------------------------------------------------
    if parts:
        head = parts[0]
        if head.startswith("@"):
            handle = head
            return ParsedURL(URLKind.CHANNEL, f"https://www.youtube.com/{handle}",
                             handle=handle, raw=raw)
        if head == "channel" and len(parts) >= 2:
            cid = parts[1]
            return ParsedURL(URLKind.CHANNEL, f"https://www.youtube.com/channel/{cid}",
                             channel_id=cid if _CHANNEL_ID_RE.match(cid) else None,
                             raw=raw)
        if head in {"c", "user"} and len(parts) >= 2:
            return ParsedURL(URLKind.CHANNEL,
                             f"https://www.youtube.com/{head}/{parts[1]}", raw=raw)
        if head in _CHANNEL_TABS and len(parts) == 1:
            return ParsedURL(URLKind.UNKNOWN, text, raw=raw)

    return ParsedURL(URLKind.UNKNOWN, text, raw=raw)


def channel_tab_url(channel_url: str, tab: str) -> str:
    """ساخت نشانی یک بخش کانال، مثل ``.../videos`` یا ``.../shorts``."""
    base = channel_url.rstrip("/")
    for suffix in _CHANNEL_TABS:
        if base.endswith("/" + suffix):
            base = base[: -(len(suffix) + 1)]
            break
    return f"{base}/{tab}"


def video_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


def thumbnail_url(video_id: str) -> str:
    """نشانی قطعی تصویر بندانگشتی (یوتیوب این را برای هر ویدیوی عمومی ارائه می‌دهد)."""
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
