#!/usr/bin/env bash
# اجراکننده برای مک و لینوکس. کاربران ویندوز به‌جای این، روی run.bat دوبار کلیک کنند.
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  echo "اولین اجرا - در حال ساخت محیط پایتون محلی..."
  python3 -m venv .venv
fi

if ! .venv/bin/python -c "import fastapi, uvicorn, jinja2, yt_dlp" 2>/dev/null; then
  echo "در حال نصب بسته‌های موردنیاز (فقط یک بار)..."
  .venv/bin/python -m pip install --upgrade pip --quiet
  .venv/bin/python -m pip install -r requirements.txt --quiet
fi

echo "در حال اجرای تحلیلگر رقبای یوتیوب روی http://localhost:8420"
exec .venv/bin/python -m app.main "$@"
