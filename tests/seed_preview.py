"""Seed the local database with FIXTURE data for UI verification only.

This exists so the interface can be exercised on machines where YouTube is not
reachable (CI, sandboxes, offline demos). It runs the real analysis pipeline but
feeds it the test fixtures instead of live yt-dlp output.

The application itself NEVER calls this. Competitors created here are prefixed
with "SAMPLE" so they cannot be mistaken for collected YouTube data, and can be
removed with the Delete button in the UI.

    python -m tests.seed_preview          # add sample competitors
    python -m tests.seed_preview --clear  # remove them again
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import repository as repo          # noqa: E402
from app.database.db import init_db                  # noqa: E402
from app.services import extractor                   # noqa: E402
from app.services.analyzer import analyze_channel_sync, analyze_video_sync  # noqa: E402
from tests.fixtures import ytdlp_payloads as fx      # noqa: E402

PREFIX = "SAMPLE"


def _variant(name: str, handle: str, channel_id: str, scale: float, subs: int):
    """Build a second/third fixture channel by scaling the base one."""
    listing = copy.deepcopy(fx.CHANNEL_LISTING)
    listing.update({"id": channel_id, "channel": name, "channel_id": channel_id,
                    "title": f"{name} - Videos", "uploader": name,
                    "uploader_id": handle, "uploader_url": f"https://www.youtube.com/{handle}",
                    "channel_url": f"https://www.youtube.com/channel/{channel_id}",
                    "channel_follower_count": subs,
                    "view_count": int(120_000_000 * scale)})
    details = {}
    for i, entry in enumerate(listing["entries"]):
        new_id = f"{channel_id[:8]}vid{i}"
        base = copy.deepcopy(fx.VIDEO_DETAILS[entry["id"]])
        entry["id"] = new_id
        entry["url"] = f"https://www.youtube.com/watch?v={new_id}"
        entry["view_count"] = int((entry["view_count"] or 0) * scale)
        entry["channel"] = name
        entry["channel_id"] = channel_id
        base.update({"id": new_id, "channel": name, "channel_id": channel_id,
                     "channel_follower_count": subs,
                     "view_count": int((base["view_count"] or 0) * scale),
                     "webpage_url": f"https://www.youtube.com/watch?v={new_id}"})
        for field in ("like_count", "comment_count"):
            if base.get(field):
                base[field] = int(base[field] * scale)
        details[new_id] = base
    shorts = copy.deepcopy(fx.SHORTS_LISTING)
    shorts["entries"] = [{"_type": "url", "id": f"{channel_id[:8]}vid2"}]
    return listing, details, shorts


CHANNELS = [
    ("SAMPLE Test Creator", "@sampletestcreator", "UCsample000000000000001", 1.0, 850_000),
    ("SAMPLE Rival Studio", "@samplerivalstudio", "UCsample000000000000002", 0.42, 310_000),
    ("SAMPLE Big Network", "@samplebignetwork", "UCsample000000000000003", 2.6, 3_400_000),
]


def seed() -> None:
    init_db()
    settings = repo.get_settings()
    for name, handle, cid, scale, subs in CHANNELS:
        listing, details, shorts = _variant(name, handle, cid, scale, subs)

        def fake(url, opts, timeout=120, _l=listing, _d=details, _s=shorts):
            if "/shorts" in url and "watch?v=" not in url:
                return _s
            for vid, payload in _d.items():
                if vid in url:
                    return payload
            return _l

        with mock.patch.object(extractor, "_extract", side_effect=fake):
            result = analyze_channel_sync(f"https://www.youtube.com/{handle}", settings)
        repo.rename_competitor(result["competitor_id"], name)
        print(f"  seeded {name} ({result['video_count']} videos)")

    with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
        analyze_video_sync("https://www.youtube.com/watch?v=dQw4w9WgXcQ", settings)
    print("  seeded 1 standalone video analysis")


def clear() -> None:
    init_db()
    removed = 0
    for competitor in repo.list_competitors():
        if (competitor.get("display_name") or "").startswith(PREFIX):
            repo.delete_competitor(competitor["id"])
            removed += 1
    print(f"  removed {removed} sample competitors")


if __name__ == "__main__":
    if "--clear" in sys.argv:
        clear()
    else:
        seed()
