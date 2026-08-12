"""مجموعه آزمون سرتاسری برای «تحلیلگر رقبای یوتیوب».

دسترسی شبکه به یوتیوب با داده‌های نمونه واقع‌گرایانه yt-dlp جایگزین شده تا کل
زنجیره (دریافت ← یکسان‌سازی ← شاخص‌ها ← SQLite ← API ← خروجی) به‌صورت قطعی
آزمون شود.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_TMP = Path(tempfile.mkdtemp(prefix="yca-test-"))
os.environ["YCA_DB_PATH"] = str(_TMP / "test.db")
os.environ["YCA_DATA_DIR"] = str(_TMP)
os.environ["YCA_EXPORT_DIR"] = str(_TMP / "exports")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import repository as repo          # noqa: E402
from app.database.db import init_db                  # noqa: E402
from app.models.schemas import ExtractionError, URLKind  # noqa: E402
from app.services import analyzer as analyzer_module  # noqa: E402
from app.services import extractor, exporter, jsruntime  # noqa: E402
from app.services.analyzer import (analyze_channel_sync, analyze_video_sync,  # noqa: E402
                                   build_highlights,
                                   build_competitor_view, build_video_view)
from app.services.comparison import build_comparison, build_leaderboard  # noqa: E402
from app.services.metrics import compute_channel_metrics, compute_video_metrics  # noqa: E402
from app.services.revenue import compute_revenue      # noqa: E402
from app.services.title_analyzer import analyze_title  # noqa: E402
from app.utils.urls import parse_youtube_url          # noqa: E402
from tests.fixtures import ytdlp_payloads as fx       # noqa: E402


class URLParsingTests(unittest.TestCase):
    def test_video_urls(self):
        cases = [
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "https://youtu.be/dQw4w9WgXcQ",
            "https://m.youtube.com/watch?v=dQw4w9WgXcQ&t=42s",
            "https://www.youtube.com/shorts/dQw4w9WgXcQ",
            "https://www.youtube.com/embed/dQw4w9WgXcQ",
            "youtube.com/watch?v=dQw4w9WgXcQ",
            "dQw4w9WgXcQ",
        ]
        for raw in cases:
            with self.subTest(raw=raw):
                parsed = parse_youtube_url(raw)
                self.assertEqual(parsed.kind, URLKind.VIDEO)
                self.assertEqual(parsed.video_id, "dQw4w9WgXcQ")
                self.assertEqual(parsed.normalized,
                                 "https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    def test_channel_urls(self):
        for raw, handle in [
            ("https://www.youtube.com/@MrBeast", "@MrBeast"),
            ("youtube.com/@MrBeast/videos", "@MrBeast"),
            ("@MrBeast", "@MrBeast"),
        ]:
            with self.subTest(raw=raw):
                parsed = parse_youtube_url(raw)
                self.assertEqual(parsed.kind, URLKind.CHANNEL)
                self.assertEqual(parsed.handle, handle)

    def test_channel_id_url(self):
        parsed = parse_youtube_url("https://www.youtube.com/channel/UCuAXFkgsw1L7xaCfnd5JJOw")
        self.assertEqual(parsed.kind, URLKind.CHANNEL)
        self.assertEqual(parsed.channel_id, "UCuAXFkgsw1L7xaCfnd5JJOw")

    def test_playlist(self):
        parsed = parse_youtube_url("https://www.youtube.com/playlist?list=PL1234567890")
        self.assertEqual(parsed.kind, URLKind.PLAYLIST)

    def test_invalid_urls(self):
        for raw in ["", "hello world", "https://vimeo.com/12345", "not a url at all"]:
            with self.subTest(raw=raw):
                self.assertEqual(parse_youtube_url(raw).kind, URLKind.UNKNOWN)


class ErrorTranslationTests(unittest.TestCase):
    def test_known_errors_are_humanised(self):
        cases = {
            "ERROR: [youtube] abc: Private video. Sign in if you've been granted access": "private",
            "ERROR: [youtube] abc: Video unavailable": "unavailable",
            "Sign in to confirm your age. This video may be inappropriate for some users.": "age_restricted",
            "HTTP Error 429: Too Many Requests": "rate_limited",
            "Unable to download webpage: <urlopen error [Errno -3] Temporary failure in name resolution>": "network",
            "ERROR: Unsupported URL: https://example.com": "unsupported",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw[:40]):
                err = extractor.translate_error(RuntimeError(raw))
                self.assertEqual(err.code, expected)
                self.assertTrue(err.message)
                self.assertNotIn("Traceback", err.message)

    def test_unknown_error_keeps_technical_detail(self):
        err = extractor.translate_error(RuntimeError("something bizarre happened"))
        self.assertEqual(err.code, "extraction_failed")
        self.assertIn("bizarre", err.technical)


class JsRuntimeTests(unittest.TestCase):
    """پیکربندی مفسر جاوااسکریپت که yt-dlp برای یوتیوب لازم دارد."""

    def test_python_opts_use_ytdlp_dict_format(self):
        """قالب باید دقیقاً {نام: {'path': ...}} باشد وگرنه yt-dlp خطا می‌دهد."""
        opts = jsruntime.ytdlp_python_opts()
        if not opts:
            self.skipTest("هیچ مفسر جاوااسکریپتی روی این ماشین نصب نیست")
        self.assertIn("js_runtimes", opts)
        for name, config in opts["js_runtimes"].items():
            self.assertIn(name, {"deno", "node", "bun", "quickjs"})
            self.assertIsInstance(config, dict)

    def test_opts_are_accepted_by_ytdlp(self):
        """yt-dlp باید همان مفسری را فعال کند که ما تعیین کرده‌ایم."""
        try:
            import yt_dlp
        except ImportError:
            self.skipTest("yt-dlp نصب نیست")
        opts = jsruntime.ytdlp_python_opts()
        if not opts:
            self.skipTest("هیچ مفسر جاوااسکریپتی روی این ماشین نصب نیست")
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, **opts}) as ydl:
            self.assertEqual(set(ydl.params["js_runtimes"]), set(opts["js_runtimes"]))

    def test_cli_args_shape(self):
        args = jsruntime.ytdlp_cli_args()
        if not args:
            self.skipTest("هیچ مفسر جاوااسکریپتی روی این ماشین نصب نیست")
        self.assertEqual(args[0], "--js-runtimes")
        self.assertRegex(args[1], r"^(deno|node|bun|quickjs)(:.+)?$")

    def test_cli_never_passes_ignore_config(self):
        """--ignore-config جلوی استفاده از مفسر پیکربندی‌شده کاربر را می‌گیرد.

        فرمان ساخته‌شده بررسی می‌شود، نه متن فایل، تا توضیحات کد باعث خطای
        کاذب نشوند.
        """
        captured = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = cmd
            return mock.Mock(returncode=0, stdout='{"id":"x"}', stderr="")

        with mock.patch.object(extractor, "_find_ytdlp_binary", return_value="yt-dlp"), \
             mock.patch.object(extractor.subprocess, "run", fake_run):
            extractor._run_cli("https://www.youtube.com/watch?v=abc", [], 30)

        cmd = captured["cmd"]
        self.assertNotIn("--ignore-config", cmd)
        if jsruntime.ytdlp_cli_args():
            self.assertIn("--js-runtimes", cmd)

    def test_extract_passes_runtime_to_ytdlp(self):
        """گزینه مفسر باید واقعاً به هر فراخوانی دریافت داده برسد."""
        captured = {}

        class FakeYDL:
            def __init__(self, params):
                captured.update(params)

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def extract_info(self, url, download=False):
                return {"id": "x", "title": "t"}

            def sanitize_info(self, info):
                return info

        with mock.patch.object(extractor, "HAS_YTDLP_MODULE", True), \
             mock.patch.object(extractor, "yt_dlp", mock.Mock(YoutubeDL=FakeYDL)):
            extractor._extract("https://www.youtube.com/watch?v=abc", {})
        expected = jsruntime.ytdlp_python_opts()
        if expected:
            self.assertEqual(captured.get("js_runtimes"), expected["js_runtimes"])

    def test_missing_runtime_error_is_humanised(self):
        err = extractor.translate_error(
            RuntimeError("ERROR: No supported JavaScript runtime could be found"))
        self.assertEqual(err.code, "js_runtime_missing")
        self.assertIn("جاوااسکریپت", err.message)
        self.assertIn("Node.js", err.hint)


class TitleAnalysisTests(unittest.TestCase):
    def test_detects_expected_patterns(self):
        result = analyze_title("I Survived 24 Hours in the Desert - SHOCKING Results")
        labels = {p["label"] for p in result["patterns"]}
        self.assertIn("دارای عدد", labels)
        self.assertIn("بقا و خطر", labels)
        self.assertIn("محدودیت زمانی", labels)
        self.assertIn("تأکید با حروف بزرگ", labels)
        self.assertEqual(result["stats"]["number_count"], 1)
        self.assertFalse(result["stats"]["is_question"])

    def test_detects_patterns_in_persian_titles(self):
        result = analyze_title("چطور در ۲۴ ساعت ۱۰۰۰ دلار درآوردم؟")
        labels = {p["label"] for p in result["patterns"]}
        self.assertIn("پرسشی", labels)
        self.assertIn("نتیجه‌محور", labels)
        self.assertTrue(result["stats"]["is_question"])

    def test_question_detection(self):
        self.assertTrue(analyze_title("Why does nobody talk about this?")["stats"]["is_question"])
        self.assertTrue(analyze_title("How to cook rice")["stats"]["is_question"])
        # علامت سؤال فارسی هم باید شناسایی شود.
        self.assertTrue(analyze_title("چرا هیچ‌کس درباره این حرف نمی‌زند؟")["stats"]["is_question"])
        self.assertTrue(analyze_title("آیا این روش جواب می‌دهد")["stats"]["is_question"])

    def test_empty_title(self):
        result = analyze_title(None)
        self.assertFalse(result["available"])
        self.assertEqual(result["patterns"], [])

    def test_no_success_claims_in_output(self):
        note = analyze_title("Best video ever")["note"]
        self.assertIn("ادعایی درباره دلیل عملکرد ویدیو نیستند", note)


class MetricsTests(unittest.TestCase):
    def _videos(self):
        return [
            {"video_id": "a", "view_count": 1000, "like_count": 100, "comment_count": 10,
             "duration": 600, "timestamp": 1700000000, "upload_date": "2023-11-14",
             "views_per_day": 5.0, "is_short": False, "live_status": "not_live"},
            {"video_id": "b", "view_count": 3000, "like_count": 300, "comment_count": 30,
             "duration": 45, "timestamp": 1702000000, "upload_date": "2023-12-08",
             "views_per_day": 15.0, "is_short": True, "live_status": "not_live"},
            {"video_id": "c", "view_count": 2000, "like_count": None, "comment_count": None,
             "duration": 900, "timestamp": 1704000000, "upload_date": "2023-12-31",
             "views_per_day": 10.0, "is_short": False, "live_status": "not_live"},
        ]

    def test_core_statistics(self):
        m = compute_channel_metrics({"subscriber_count": 100000}, self._videos())
        s = m["_summary"]
        self.assertEqual(s["avg_views"], 2000.0)
        self.assertEqual(s["median_views"], 2000)
        self.assertEqual(s["max_views"], 3000)
        self.assertEqual(s["min_views"], 1000)
        self.assertEqual(s["sample_size"], 3)

    def test_missing_data_is_unavailable_not_zero(self):
        videos = [{"video_id": "x", "view_count": None, "like_count": None,
                   "comment_count": None, "duration": None, "timestamp": None,
                   "views_per_day": None, "is_short": False}]
        m = compute_channel_metrics({}, videos)
        self.assertEqual(m["avg_views"]["quality"], "unavailable")
        self.assertIsNone(m["avg_views"]["value"])
        self.assertEqual(m["like_rate"]["quality"], "unavailable")
        self.assertEqual(m["views_per_subscriber"]["quality"], "unavailable")

    def test_quality_flags(self):
        m = compute_channel_metrics({"subscriber_count": 100000}, self._videos())
        self.assertEqual(m["subscriber_count"]["quality"], "collected")
        self.assertEqual(m["avg_views"]["quality"], "calculated")
        self.assertEqual(m["views_per_subscriber"]["quality"], "calculated")

    def test_shorts_ratio(self):
        m = compute_channel_metrics({}, self._videos())
        self.assertAlmostEqual(m["_summary"]["shorts_ratio"], 33.3, places=1)

    def test_like_rate_ignores_videos_without_likes(self):
        m = compute_channel_metrics({}, self._videos())
        # (100+300) / (1000+3000) = 10%
        self.assertAlmostEqual(m["_summary"]["like_rate"], 10.0, places=3)

    def test_video_metrics(self):
        video = {"view_count": 10000, "like_count": 500, "comment_count": 50,
                 "timestamp": None, "upload_date": None}
        m = compute_video_metrics(video, subscriber_count=100000)
        self.assertAlmostEqual(m["_summary"]["like_rate"], 5.0)
        self.assertAlmostEqual(m["_summary"]["comment_rate"], 0.5)
        self.assertAlmostEqual(m["_summary"]["views_per_subscriber"], 0.1)
        self.assertIsNone(m["_summary"]["views_per_day"])  # no date -> N/A


class RevenueTests(unittest.TestCase):
    def test_disabled_by_default(self):
        result = compute_revenue({}, {"est_channel_monthly_views": 1_000_000},
                                 {"revenue_mode": False, "global_rpm": 3.0})
        self.assertFalse(result["enabled"])
        self.assertEqual(result["metrics"], {})

    def test_monthly_estimate(self):
        settings = {"revenue_mode": True, "global_rpm": 4.0,
                    "currency_code": "USD", "currency_rate": 1.0}
        result = compute_revenue({}, {"est_channel_monthly_views": 1_000_000,
                                      "videos_per_month": 4}, settings)
        self.assertTrue(result["enabled"])
        self.assertEqual(result["_summary"]["est_monthly_revenue"], 4000.0)
        self.assertEqual(result["metrics"]["est_monthly_revenue"]["quality"], "estimated")
        self.assertIn("درآمد واقعی", result["disclaimer"])

    def test_custom_rpm_and_currency(self):
        settings = {"revenue_mode": True, "global_rpm": 2.0,
                    "currency_code": "EUR", "currency_rate": 0.5}
        result = compute_revenue({"custom_rpm": 10.0},
                                 {"est_channel_monthly_views": 1_000_000}, settings)
        # ۱ میلیون/۱۰۰۰ × ۱۰ = ۱۰۰۰۰ دلار -> × ۰٫۵ = ۵۰۰۰ یورو
        self.assertEqual(result["_summary"]["est_monthly_revenue"], 5000.0)


class PipelineTests(unittest.TestCase):
    """کل مسیر دریافت -> ذخیره -> خواندن دوباره، روی داده‌های نمونه."""

    @classmethod
    def setUpClass(cls):
        init_db()

    def setUp(self):
        self.settings = repo.get_settings()
        self.settings["deep_workers"] = 2

    def test_channel_analysis_pipeline(self):
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            result = analyze_channel_sync("https://www.youtube.com/@testcreator", self.settings)

        self.assertEqual(result["kind"], "channel")
        self.assertEqual(result["video_count"], 5)
        self.assertEqual(result["channel"]["channel_name"], "Test Creator")
        self.assertEqual(result["channel"]["subscriber_count"], 850_000)

        view = build_competitor_view(result["competitor_id"])
        self.assertEqual(len(view["videos"]), 5)

        summary = view["metrics"]["_summary"]
        self.assertEqual(summary["max_views"], 3_100_000)
        self.assertEqual(summary["min_views"], 410_000)
        self.assertEqual(summary["sample_size"], 5)

        # بخش شورتز دقیقاً یک شورتز از پنج ویدیو را تأیید کرد.
        self.assertEqual(summary["shorts_count"], 1)
        self.assertAlmostEqual(summary["shorts_ratio"], 20.0)

        # دریافت عمیق، پسند و دیدگاه را ادغام کرد.
        by_id = {v["video_id"]: v for v in view["videos"]}
        self.assertEqual(by_id["vidAAAAAAA1"]["like_count"], 96_000)
        self.assertEqual(by_id["vidAAAAAAA1"]["comment_count"], 7_400)
        # دیدگاه بسته، None می‌ماند -> رابط کاربری «نامشخص» نشان می‌دهد.
        self.assertIsNone(by_id["vidAAAAAAA3"]["comment_count"])
        # بازدید روزانه برای ویدیوهای دارای تاریخ محاسبه می‌شود.
        self.assertIsNotNone(by_id["vidAAAAAAA1"]["views_per_day"])

    def test_pipeline_builds_report_highlights(self):
        """گزارش رقابتی باید بهترین/بدترین ویدیوها و مقایسه شورتز را بسازد."""
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            result = analyze_channel_sync("https://www.youtube.com/@testcreator",
                                          self.settings)
        view = build_competitor_view(result["competitor_id"])
        highlights = view["metrics"]["_highlights"]

        # بهترین‌ها باید نزولی و بر پایه بازدید مرتب باشند.
        best_views = [v["view_count"] for v in highlights["best"]]
        self.assertEqual(best_views, sorted(best_views, reverse=True))
        self.assertEqual(best_views[0], 3_100_000)

        svl = highlights["shorts_vs_long"]
        self.assertEqual(svl["shorts_count"], 1)
        self.assertEqual(svl["longform_count"], 4)
        self.assertIsNotNone(svl["shorts_avg_views"])
        self.assertIsNotNone(svl["longform_avg_views"])

        # تناوب انتشار باید ماه‌به‌ماه و مرتب‌شده باشد.
        months = [c["month"] for c in highlights["cadence"]]
        self.assertEqual(months, sorted(months))

    def test_highlights_never_invent_missing_views(self):
        """ویدیوی بدون بازدید نباید صفر فرض شود؛ باید کنار گذاشته شود."""
        highlights = build_highlights([
            {"video_id": "a", "title": "دارای بازدید", "view_count": 100, "is_short": False},
            {"video_id": "b", "title": "بدون بازدید", "view_count": None, "is_short": False},
        ])
        self.assertEqual(highlights["ranked_videos"], 1)
        self.assertEqual([v["video_id"] for v in highlights["best"]], ["a"])
        self.assertEqual(highlights["shorts_vs_long"]["shorts_avg_views"], None)
        self.assertEqual(highlights["shorts_vs_long"]["longform_avg_views"], 100)

    def test_best_and_worst_never_overlap(self):
        """در کانال کوچک نباید یک ویدیو هم «برترین» باشد هم «کم‌بازده‌ترین»."""
        for count in (3, 5, 6, 8, 12):
            videos = [{"video_id": f"v{i}", "title": f"ویدیو {i}",
                       "view_count": (i + 1) * 100, "is_short": False}
                      for i in range(count)]
            h = build_highlights(videos)
            best = {v["video_id"] for v in h["best"]}
            worst = {v["video_id"] for v in h["worst"]}
            with self.subTest(count=count):
                self.assertFalse(best & worst)
                if count <= 5:
                    self.assertEqual(h["worst"], [])
                # کم‌بازده‌ترین باید صعودی باشد (کمترین بازدید اول).
                wv = [v["view_count"] for v in h["worst"]]
                self.assertEqual(wv, sorted(wv))

    def test_channel_with_no_videos_raises_clear_error(self):
        """کانال بدون ویدیو باید خطای قابل فهم بدهد، نه فروپاشی."""
        empty = {"_type": "playlist", "id": "UCempty", "channel": "کانال خالی",
                 "channel_id": "UCempty", "entries": []}
        with mock.patch.object(extractor, "_extract", return_value=empty):
            with self.assertRaises(ExtractionError) as ctx:
                extractor.fetch_channel_listing("https://www.youtube.com/@empty",
                                                self.settings)
        self.assertEqual(ctx.exception.code, "channel_empty")
        self.assertTrue(ctx.exception.hint)

    def test_shorts_only_channel_falls_back_to_shorts_tab(self):
        """کانالی که فقط شورتز دارد باید از بخش شورتز تحلیل شود."""
        def fake(url, opts, timeout=120):
            if "/shorts" in url:
                return fx.SHORTS_LISTING
            return {"_type": "playlist", "id": "UCs", "channel": "فقط شورتز",
                    "channel_id": "UCs", "entries": []}

        with mock.patch.object(extractor, "_extract", side_effect=fake):
            _, videos = extractor.fetch_channel_listing(
                "https://www.youtube.com/@shortsonly", self.settings)
        self.assertTrue(videos)
        self.assertTrue(all(v["is_short"] for v in videos))

    def test_reanalysis_is_idempotent(self):
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            first = analyze_channel_sync("https://www.youtube.com/@testcreator", self.settings)
            second = analyze_channel_sync("https://www.youtube.com/@testcreator", self.settings)
        self.assertEqual(first["competitor_id"], second["competitor_id"])
        self.assertEqual(len(repo.get_videos(second["competitor_id"])), 5)
        self.assertEqual(len([c for c in repo.list_competitors()
                              if c["channel_id"] == "UCtestchannel00000000001"]), 1)

    def test_video_analysis_pipeline(self):
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            result = analyze_video_sync(
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ", self.settings)
        self.assertEqual(result["kind"], "video")
        self.assertEqual(result["video"]["video_id"], "dQw4w9WgXcQ")
        self.assertEqual(result["video"]["view_count"], 1_650_000_000)
        self.assertEqual(result["video"]["upload_date"], "2009-10-25")
        self.assertIn("Music", result["video"]["categories"])

        view = build_video_view("dQw4w9WgXcQ")
        self.assertIsNotNone(view)
        self.assertTrue(view["title_analysis"]["available"])
        self.assertIsNotNone(view["metrics"]["_summary"]["views_per_day"])

    def test_deep_fetch_failure_falls_back_to_flat_data(self):
        def flaky(url, opts, timeout=120):
            if "vidAAAAAAA2" in url:
                raise ExtractionError("private", "This video is private.")
            return fx.fake_extract(url, opts, timeout)

        with mock.patch.object(extractor, "_extract", side_effect=flaky):
            result = analyze_channel_sync("https://www.youtube.com/@testcreator", self.settings)

        videos = {v["video_id"]: v for v in repo.get_videos(result["competitor_id"])}
        self.assertEqual(len(videos), 5)                       # nothing dropped
        self.assertEqual(videos["vidAAAAAAA2"]["detail_level"], "flat")
        self.assertIsNone(videos["vidAAAAAAA2"]["like_count"])  # N/A, not fabricated
        self.assertEqual(videos["vidAAAAAAA1"]["detail_level"], "full")

    def test_shorts_tab_unavailable_is_tolerated(self):
        def no_shorts(url, opts, timeout=120):
            if "/shorts" in url and "watch?v=" not in url:
                raise ExtractionError("no_tab", "This channel does not have a Shorts tab.")
            return fx.fake_extract(url, opts, timeout)

        with mock.patch.object(extractor, "_extract", side_effect=no_shorts):
            result = analyze_channel_sync("https://www.youtube.com/@testcreator", self.settings)
        self.assertEqual(result["video_count"], 5)


class PersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            cls.result = analyze_channel_sync("https://www.youtube.com/@testcreator",
                                              repo.get_settings())

    def test_rename_and_persist(self):
        # اول تحلیل دوباره: ممکن است آزمون‌های دیگر این کلاس سطر مشترک را حذف کرده باشند.
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            cid = analyze_channel_sync("https://www.youtube.com/@testcreator",
                                       repo.get_settings())["competitor_id"]
        self.assertTrue(repo.rename_competitor(cid, "My Main Rival"))
        self.assertEqual(repo.get_competitor(cid)["display_name"], "My Main Rival")
        # تحلیل دوباره نباید نام انتخابی کاربر را از بین ببرد.
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            analyze_channel_sync("https://www.youtube.com/@testcreator", repo.get_settings())
        self.assertEqual(repo.get_competitor(cid)["display_name"], "My Main Rival")

    def test_settings_roundtrip(self):
        repo.update_settings({"max_videos": 45, "revenue_mode": True, "global_rpm": 3.5})
        settings = repo.get_settings()
        self.assertEqual(settings["max_videos"], 45)
        self.assertTrue(settings["revenue_mode"])
        self.assertEqual(settings["global_rpm"], 3.5)
        repo.update_settings({"max_videos": 30, "revenue_mode": False})

    def test_delete_cascades(self):
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            temp = analyze_channel_sync("https://www.youtube.com/@testcreator",
                                        repo.get_settings())
        cid = temp["competitor_id"]
        self.assertTrue(repo.delete_competitor(cid))
        self.assertIsNone(repo.get_competitor(cid))
        self.assertEqual(repo.get_videos(cid), [])


class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            cls.cid = analyze_channel_sync("https://www.youtube.com/@testcreator",
                                           repo.get_settings())["competitor_id"]

    def test_comparison_structure(self):
        cmp = build_comparison([self.cid])
        self.assertEqual(len(cmp["competitors"]), 1)
        self.assertIn("avg_views", cmp["best"])
        self.assertIn("metric_definitions", cmp)

    def test_leaderboard_ranks_and_excludes_missing(self):
        lb = build_leaderboard("avg_views")
        self.assertTrue(lb["rows"])
        self.assertIn("leaders", lb)
        for row in lb["rows"]:
            if row["metrics"].get("avg_views") is None:
                self.assertIsNone(row["rank"])


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            cls.cid = analyze_channel_sync("https://www.youtube.com/@testcreator",
                                           repo.get_settings())["competitor_id"]

    def test_json_export_structure(self):
        payload = exporter.build_json_payload([self.cid])
        self.assertEqual(payload["export_format"], "yca.v1")
        self.assertIn("quality_states", payload["notes"])
        competitor = payload["competitors"][0]
        for key in ("channel", "metrics", "metrics_summary", "videos",
                    "title_patterns", "revenue_estimate"):
            self.assertIn(key, competitor)
        self.assertEqual(len(competitor["videos"]), 5)
        self.assertEqual(competitor["channel"]["subscriber_count"], 850_000)

    def test_json_file_written_and_valid(self):
        import json
        path, name = exporter.export_json([self.cid])
        self.assertTrue(Path(path).exists())
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.assertEqual(data["export_format"], "yca.v1")
        self.assertTrue(name.endswith(".json"))

    def test_videos_csv(self):
        import csv
        import io
        content = exporter.build_videos_csv([self.cid])
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(rows), 5)
        self.assertIn("بازدید", rows[0])
        self.assertIn("بازدید روزانه", rows[0])
        # نبود تعداد دیدگاه باید عیناً «نامشخص» باشد، نه خالی و نه صفر.
        short_row = [r for r in rows if r["شناسه ویدیو"] == "vidAAAAAAA3"][0]
        self.assertEqual(short_row["دیدگاه"], "نامشخص")
        self.assertEqual(short_row["نوع"], "شورتز")

    def test_summary_csv(self):
        import csv
        import io
        content = exporter.build_summary_csv([self.cid])
        rows = list(csv.DictReader(io.StringIO(content)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["مشترکان (دریافتی)"], "850000")
        self.assertIn("میانگین بازدید (محاسبه‌شده)", rows[0])

    def test_csv_file_written(self):
        path, name = exporter.export_csv("videos", [self.cid])
        self.assertTrue(Path(path).exists())
        self.assertTrue(name.endswith(".csv"))
        self.assertIn("عنوان ویدیو", Path(path).read_text(encoding="utf-8-sig"))


class APITests(unittest.TestCase):
    """آزمودن لایه HTTP با TestClient فریم‌ورک FastAPI."""

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from app.main import app
        init_db()
        cls.client = TestClient(app)
        with mock.patch.object(extractor, "_extract", side_effect=fx.fake_extract):
            cls.cid = analyze_channel_sync("https://www.youtube.com/@testcreator",
                                           repo.get_settings())["competitor_id"]

    def test_health_and_index(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("تحلیلگر رقبای یوتیوب", page.text)
        self.assertIn('lang="fa"', page.text)
        self.assertIn('dir="rtl"', page.text)

    def test_status_endpoint(self):
        data = self.client.get("/api/status").json()
        self.assertIn("checks", data)
        names = {c["name"] for c in data["checks"]}
        self.assertEqual(names,
                         {"Python", "yt-dlp", "مفسر جاوااسکریپت", "Node.js", "FFmpeg"})

    def test_status_reports_js_runtime_and_environment(self):
        """وضعیت باید مفسر جاوااسکریپت و ابزارهای محیطی را جدا گزارش کند."""
        data = self.client.get("/api/status").json()
        self.assertIn("js_runtime", data)
        self.assertIn("all", data["js_runtime"])
        env_names = {c["name"] for c in data["environment"]}
        self.assertEqual(env_names, {"Agent Reach", "mcporter"})
        # ابزارهای محیطی نباید تحلیل یوتیوب را مسدود کنند.
        self.assertTrue(all(c["required"] is False for c in data["environment"]))
        # هیچ شبکه اجتماعی دیگری نباید در وضعیت باشد.
        blob = json.dumps(data, ensure_ascii=False).lower()
        for platform in ("instagram", "tiktok", "reddit", "bilibili", "facebook"):
            self.assertNotIn(platform, blob)

    def test_analyze_rejects_bad_kind(self):
        r = self.client.post("/api/analyze",
                             json={"url": "https://youtu.be/dQw4w9WgXcQ", "kind": "tiktok"})
        self.assertEqual(r.status_code, 400)

    def test_analyze_accepts_explicit_kind(self):
        """دکمه‌های «تحلیل کانال» و «تحلیل ویدیو» نوع را صریح می‌فرستند."""
        captured = {}

        def fake_start(url, kind=None):
            captured["url"], captured["kind"] = url, kind
            from app.models.schemas import Job
            return Job(id="test0000", url=url, kind=kind or "video")

        with mock.patch.object(analyzer_module, "start_analysis", fake_start):
            r = self.client.post("/api/analyze",
                                 json={"url": "https://youtu.be/dQw4w9WgXcQ",
                                       "kind": "channel"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(captured["kind"], "channel")

    def test_detect_endpoint(self):
        r = self.client.post("/api/detect",
                             json={"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"})
        self.assertEqual(r.json()["kind"], "video")
        r = self.client.post("/api/detect", json={"url": "garbage"})
        self.assertEqual(r.json()["kind"], "unknown")

    def test_competitors_endpoints(self):
        listing = self.client.get("/api/competitors").json()
        self.assertTrue(listing["competitors"])
        detail = self.client.get(f"/api/competitors/{self.cid}").json()
        self.assertEqual(len(detail["videos"]), 5)
        self.assertIn("metrics", detail)

    def test_rename_via_api(self):
        r = self.client.patch(f"/api/competitors/{self.cid}",
                              json={"display_name": "Renamed Rival"})
        self.assertEqual(r.json()["display_name"], "Renamed Rival")
        bad = self.client.patch(f"/api/competitors/{self.cid}", json={"display_name": "  "})
        self.assertEqual(bad.status_code, 400)

    def test_invalid_url_returns_friendly_error(self):
        import time
        r = self.client.post("/api/analyze", json={"url": "this is not a url"})
        if r.status_code == 503:
            self.skipTest("yt-dlp unavailable in this environment")
        job_id = r.json()["id"]
        for _ in range(50):
            job = self.client.get(f"/api/analyze/{job_id}").json()
            if job["status"] in {"done", "failed"}:
                break
            time.sleep(0.1)
        self.assertEqual(job["status"], "failed")
        self.assertEqual(job["error"]["code"], "invalid_url")
        self.assertNotIn("Traceback", job["error"]["message"])
        self.assertTrue(job["error"]["hint"])

    def test_missing_video_404(self):
        r = self.client.get("/api/videos/nonexistent1")
        self.assertEqual(r.status_code, 404)
        self.assertIn("error", r.json())

    def test_export_endpoints(self):
        j = self.client.get(f"/api/export/json?ids={self.cid}&download=false")
        self.assertEqual(j.status_code, 200)
        self.assertEqual(j.json()["export_format"], "yca.v1")
        c = self.client.get(f"/api/export/csv?kind=videos&ids={self.cid}")
        self.assertEqual(c.status_code, 200)

    def test_settings_endpoint_validates(self):
        ok = self.client.post("/api/settings", json={"max_videos": 50})
        self.assertEqual(ok.json()["max_videos"], 50)
        clamped = self.client.post("/api/settings", json={"max_videos": 99999})
        self.assertEqual(clamped.json()["max_videos"], 200)
        bad = self.client.post("/api/settings", json={"max_videos": "abc"})
        self.assertEqual(bad.status_code, 400)
        self.client.post("/api/settings", json={"max_videos": 30})

    def test_compare_and_leaderboard(self):
        cmp = self.client.get(f"/api/compare?ids={self.cid}").json()
        self.assertTrue(cmp["competitors"])
        lb = self.client.get("/api/leaderboard?sort=median_views").json()
        self.assertEqual(lb["sort_key"], "median_views")


if __name__ == "__main__":
    unittest.main(verbosity=2)
