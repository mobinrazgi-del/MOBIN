#!/usr/bin/env bash
# Launcher for macOS / Linux. Windows users double-click run.bat instead.
set -e
cd "$(dirname "$0")"

if [ ! -x ".venv/bin/python" ]; then
  echo "First run - creating a local Python environment..."
  python3 -m venv .venv
fi

if ! .venv/bin/python -c "import fastapi, uvicorn, jinja2, yt_dlp" 2>/dev/null; then
  echo "Installing required packages (one time)..."
  .venv/bin/python -m pip install --upgrade pip --quiet
  .venv/bin/python -m pip install -r requirements.txt --quiet
fi

echo "Starting YouTube Competitor Analyzer on http://localhost:8420"
exec .venv/bin/python -m app.main "$@"
