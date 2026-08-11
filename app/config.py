"""پیکربندی برنامه و تنظیمات پیش‌فرض.

همه پیکربندی محلی است. هیچ چیزی اینجا با سرویس ابری حرف نمی‌زند.
تنظیماتی که هنگام اجرا قابل تغییرند در جدول ``settings`` پایگاه داده SQLite
نگهداری می‌شوند (نگاه کنید به ``app.database.repository``)؛ این ماژول فقط
مسیرها و مقادیر پیش‌فرض را نگه می‌دارد.
"""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "تحلیلگر رقبای یوتیوب"
APP_SUBTITLE = "داشبورد تحلیل محلی کانال‌ها و ویدیوهای یوتیوب"
APP_VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# مسیرها
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
DATA_DIR = Path(os.environ.get("YCA_DATA_DIR", BASE_DIR / "data"))
EXPORT_DIR = Path(os.environ.get("YCA_EXPORT_DIR", BASE_DIR / "exports"))
FRONTEND_DIR = APP_DIR / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"
TEMPLATE_DIR = FRONTEND_DIR / "templates"
DB_PATH = Path(os.environ.get("YCA_DB_PATH", DATA_DIR / "analyzer.db"))

for _d in (DATA_DIR, EXPORT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# سرور
# ---------------------------------------------------------------------------
HOST = os.environ.get("YCA_HOST", "127.0.0.1")
PORT = int(os.environ.get("YCA_PORT", "8420"))

# ---------------------------------------------------------------------------
# پیش‌فرض‌های دریافت داده (کاربر می‌تواند از صفحه تنظیمات تغییرشان دهد)
# ---------------------------------------------------------------------------
DEFAULT_SETTINGS: dict[str, object] = {
    # چند ویدیوی اخیر برای هر کانال نگه داشته شود.
    "max_videos": 30,
    # دریافت فراداده کامل هر ویدیو (پسند / دیدگاه / برچسب / تاریخ دقیق).
    # بدون این، فهرست سریع و ساده yt-dlp تعداد پسند و دیدگاه ندارد.
    "deep_fetch": True,
    # تعداد کارگرهای هم‌زمان yt-dlp برای دریافت عمیق. کم نگه دارید تا فشار زیادی وارد نشود.
    "deep_workers": 4,
    # بخش /shorts کانال هم بررسی شود تا نسبت شورتز قابل اتکا باشد.
    "include_shorts_tab": True,
    # مهلت سوکت (ثانیه) که به yt-dlp داده می‌شود.
    "socket_timeout": 30,
    # تعداد تلاش مجدد برای یک بار دریافت داده.
    "retries": 2,
    # حالت درآمد
    "revenue_mode": False,
    "global_rpm": 2.0,          # دلار به ازای هر ۱۰۰۰ بازدید درآمدزا (ورودی کاربر)
    "currency_code": "USD",
    "currency_rate": 1.0,        # ۱ دلار = چند واحد پول محلی (دستی، هرگز زنده دریافت نمی‌شود)
    # مدتی (ثانیه) که ویدیوی مساوی یا کوتاه‌تر از آن، وقتی بخش /shorts نتواند
    # تأیید کند، شورتز حساب می‌شود.
    "shorts_max_duration": 60,
}

# گزینه‌های پایه yt-dlp که همه فراخوانی‌های دریافت داده از آن استفاده می‌کنند.
YTDLP_BASE_OPTS: dict[str, object] = {
    "quiet": True,
    "no_warnings": True,
    "noprogress": True,
    "skip_download": True,
    "ignoreerrors": False,
    "nocheckcertificate": False,
    # هرگز به کوکی‌ها یا حساب کاربری مرورگر کاربر دست زده نمی‌شود.
    "cookiefile": None,
    "cookiesfrombrowser": None,
}
