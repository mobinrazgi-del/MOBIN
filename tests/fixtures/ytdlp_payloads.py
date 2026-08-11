"""داده‌های نمونه واقع‌گرایانه از دیکشنری اطلاعات yt-dlp.

این‌ها دقیقاً همان نام فیلدها و ساختارهایی هستند که yt-dlp برای یوتیوب برمی‌گرداند
(ورودی‌های پلی‌لیست با ``extract_flat`` و دریافت کامل ویدیو)، تا کل زنجیره بدون
دسترسی شبکه قابل آزمایش باشد. فقط مجموعه آزمون از آن‌ها استفاده می‌کند — خود
برنامه هرگز آن‌ها را نمی‌خواند.
"""
from __future__ import annotations

import time

_NOW = int(time.time())
DAY = 86400


def _ts(days_ago: int) -> int:
    return _NOW - days_ago * DAY


def _date(days_ago: int) -> str:
    return time.strftime("%Y%m%d", time.gmtime(_ts(days_ago)))


# دریافت کامل یک ویدیو، همان‌طور که `yt-dlp -J <video url>` برمی‌گرداند.
FULL_VIDEO = {
    "id": "dQw4w9WgXcQ",
    "title": "Rick Astley - Never Gonna Give You Up (Official Video)",
    "fulltitle": "Rick Astley - Never Gonna Give You Up (Official Video)",
    "description": "The official video for Never Gonna Give You Up.",
    "duration": 212,
    "view_count": 1_650_000_000,
    "like_count": 18_400_000,
    "comment_count": 2_400_000,
    "channel": "Rick Astley",
    "channel_id": "UCuAXFkgsw1L7xaCfnd5JJOw",
    "channel_url": "https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw",
    "uploader": "Rick Astley",
    "uploader_id": "@RickAstleyYT",
    "uploader_url": "https://www.youtube.com/@RickAstleyYT",
    "channel_follower_count": 4_200_000,
    "upload_date": "20091025",
    "timestamp": 1256427600,
    "webpage_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "thumbnail": "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg",
    "thumbnails": [
        {"url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg", "width": 480, "height": 360},
        {"url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/maxresdefault.jpg", "width": 1920, "height": 1080},
    ],
    "categories": ["Music"],
    "tags": ["rick astley", "never gonna give you up", "80s"],
    "live_status": "not_live",
    "availability": "public",
    "age_limit": 0,
}

# فهرست ساده یک کانال: `yt-dlp -J --flat-playlist <channel>/videos`.
CHANNEL_LISTING = {
    "_type": "playlist",
    "id": "UCtestchannel00000000001",
    "title": "Test Creator - Videos",
    "channel": "Test Creator",
    "channel_id": "UCtestchannel00000000001",
    "channel_url": "https://www.youtube.com/channel/UCtestchannel00000000001",
    "uploader": "Test Creator",
    "uploader_id": "@testcreator",
    "uploader_url": "https://www.youtube.com/@testcreator",
    "channel_follower_count": 850_000,
    "description": "We test things so you do not have to.",
    "playlist_count": 5,
    "view_count": 120_000_000,
    "channel_is_verified": True,
    "thumbnails": [
        {"id": "avatar_uncropped", "url": "https://yt3.example/avatar.jpg",
         "width": 900, "height": 900},
        {"id": "banner_uncropped", "url": "https://yt3.example/banner.jpg",
         "width": 2560, "height": 424},
    ],
    "entries": [
        {"_type": "url", "id": "vidAAAAAAA1",
         "title": "I Survived 24 Hours in the Desert - SHOCKING Results",
         "url": "https://www.youtube.com/watch?v=vidAAAAAAA1",
         "duration": 1043, "view_count": 2_400_000,
         "channel": "Test Creator", "channel_id": "UCtestchannel00000000001"},
        {"_type": "url", "id": "vidAAAAAAA2",
         "title": "5 Cooking Mistakes You Should Never Make",
         "url": "https://www.youtube.com/watch?v=vidAAAAAAA2",
         "duration": 725, "view_count": 640_000,
         "channel": "Test Creator", "channel_id": "UCtestchannel00000000001"},
        {"_type": "url", "id": "vidAAAAAAA3",
         "title": "Why nobody talks about this",
         "url": "https://www.youtube.com/watch?v=vidAAAAAAA3",
         "duration": 44, "view_count": 3_100_000,
         "channel": "Test Creator", "channel_id": "UCtestchannel00000000001"},
        {"_type": "url", "id": "vidAAAAAAA4",
         "title": "How I Built a Studio in 7 Days",
         "url": "https://www.youtube.com/watch?v=vidAAAAAAA4",
         "duration": 1580, "view_count": 410_000,
         "channel": "Test Creator", "channel_id": "UCtestchannel00000000001"},
        {"_type": "url", "id": "vidAAAAAAA5",
         "title": "The Best Street Food in Tokyo",
         "url": "https://www.youtube.com/watch?v=vidAAAAAAA5",
         "duration": 968, "view_count": 890_000,
         "channel": "Test Creator", "channel_id": "UCtestchannel00000000001"},
    ],
}

SHORTS_LISTING = {
    "_type": "playlist",
    "id": "UCtestchannel00000000001-shorts",
    "title": "Test Creator - Shorts",
    "entries": [
        {"_type": "url", "id": "vidAAAAAAA3", "title": "Why nobody talks about this",
         "url": "https://www.youtube.com/shorts/vidAAAAAAA3", "duration": 44,
         "view_count": 3_100_000},
    ],
}

# جزئیات کامل هر ویدیو بر پایه شناسه، همان‌طور که دریافت عمیق آن‌ها را می‌گیرد.
VIDEO_DETAILS = {
    "vidAAAAAAA1": {
        "id": "vidAAAAAAA1",
        "title": "I Survived 24 Hours in the Desert - SHOCKING Results",
        "description": "We spent a full day in extreme heat.",
        "duration": 1043, "view_count": 2_400_000, "like_count": 96_000,
        "comment_count": 7_400, "channel": "Test Creator",
        "channel_id": "UCtestchannel00000000001",
        "channel_follower_count": 850_000,
        "upload_date": _date(12), "timestamp": _ts(12),
        "webpage_url": "https://www.youtube.com/watch?v=vidAAAAAAA1",
        "thumbnail": "https://i.ytimg.com/vi/vidAAAAAAA1/hqdefault.jpg",
        "categories": ["Entertainment"], "tags": ["survival", "challenge", "desert"],
        "live_status": "not_live", "availability": "public",
    },
    "vidAAAAAAA2": {
        "id": "vidAAAAAAA2",
        "title": "5 Cooking Mistakes You Should Never Make",
        "description": "Common kitchen errors.",
        "duration": 725, "view_count": 640_000, "like_count": 21_000,
        "comment_count": 1_900, "channel": "Test Creator",
        "channel_id": "UCtestchannel00000000001",
        "channel_follower_count": 850_000,
        "upload_date": _date(30), "timestamp": _ts(30),
        "webpage_url": "https://www.youtube.com/watch?v=vidAAAAAAA2",
        "thumbnail": "https://i.ytimg.com/vi/vidAAAAAAA2/hqdefault.jpg",
        "categories": ["Howto & Style"], "tags": ["cooking", "tips"],
        "live_status": "not_live", "availability": "public",
    },
    "vidAAAAAAA3": {
        "id": "vidAAAAAAA3",
        "title": "Why nobody talks about this",
        "description": "",
        "duration": 44, "view_count": 3_100_000, "like_count": 180_000,
        "comment_count": None,          # دیدگاه‌ها بسته است -> باید «نامشخص» نمایش داده شود
        "channel": "Test Creator", "channel_id": "UCtestchannel00000000001",
        "channel_follower_count": 850_000,
        "upload_date": _date(6), "timestamp": _ts(6),
        "webpage_url": "https://www.youtube.com/shorts/vidAAAAAAA3",
        "thumbnail": "https://i.ytimg.com/vi/vidAAAAAAA3/hqdefault.jpg",
        "categories": ["Entertainment"], "tags": [],
        "live_status": "not_live", "availability": "public",
    },
    "vidAAAAAAA4": {
        "id": "vidAAAAAAA4",
        "title": "How I Built a Studio in 7 Days",
        "description": "Full build log.",
        "duration": 1580, "view_count": 410_000, "like_count": 15_500,
        "comment_count": 980, "channel": "Test Creator",
        "channel_id": "UCtestchannel00000000001",
        "channel_follower_count": 850_000,
        "upload_date": _date(60), "timestamp": _ts(60),
        "webpage_url": "https://www.youtube.com/watch?v=vidAAAAAAA4",
        "thumbnail": "https://i.ytimg.com/vi/vidAAAAAAA4/hqdefault.jpg",
        "categories": ["Education"], "tags": ["diy", "studio"],
        "live_status": "not_live", "availability": "public",
    },
    "vidAAAAAAA5": {
        "id": "vidAAAAAAA5",
        "title": "The Best Street Food in Tokyo",
        "description": "Food tour.",
        "duration": 968, "view_count": 890_000, "like_count": 34_000,
        "comment_count": 2_600, "channel": "Test Creator",
        "channel_id": "UCtestchannel00000000001",
        "channel_follower_count": 850_000,
        "upload_date": _date(90), "timestamp": _ts(90),
        "webpage_url": "https://www.youtube.com/watch?v=vidAAAAAAA5",
        "thumbnail": "https://i.ytimg.com/vi/vidAAAAAAA5/hqdefault.jpg",
        "categories": ["Travel & Events"], "tags": ["food", "tokyo", "japan"],
        "live_status": "not_live", "availability": "public",
    },
}


def fake_extract(url: str, opts: dict, timeout: int = 120):
    """جایگزین ``extractor._extract`` که آزمون‌ها از آن استفاده می‌کنند."""
    if "/shorts" in url and "watch?v=" not in url:
        return SHORTS_LISTING
    if "/videos" in url or url.rstrip("/").endswith(("@testcreator", "UCtestchannel00000000001")):
        return CHANNEL_LISTING
    for vid, payload in VIDEO_DETAILS.items():
        if vid in url:
            return payload
    if "dQw4w9WgXcQ" in url:
        return FULL_VIDEO
    raise AssertionError(f"Unexpected URL in test: {url}")
