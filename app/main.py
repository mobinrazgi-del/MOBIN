"""FastAPI application entry point.

Serves the single-page dashboard plus the local JSON API. Binds to localhost by
default; nothing is sent anywhere off this machine.
"""
from __future__ import annotations

import logging
import sys
import threading
import webbrowser
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import router as api_router
from app.config import (APP_NAME, APP_SUBTITLE, APP_VERSION, HOST, PORT,
                        STATIC_DIR, TEMPLATE_DIR)
from app.database.db import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-7s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("yca")

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    log.info("%s v%s ready at http://%s:%s", APP_NAME, APP_VERSION, HOST, PORT)
    yield


app = FastAPI(title=APP_NAME, version=APP_VERSION, docs_url="/api/docs",
              redoc_url=None, lifespan=lifespan)
app.include_router(api_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {"app_name": APP_NAME, "app_subtitle": APP_SUBTITLE,
         "app_version": APP_VERSION},
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": APP_VERSION}


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Return API errors in the shape the frontend understands."""
    if request.url.path.startswith("/api"):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": f"http_{exc.status_code}",
                               "message": str(exc.detail),
                               "hint": "", "technical": ""}},
        )
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc.detail)})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "invalid_request",
                           "message": "The request was not understood.",
                           "hint": "", "technical": str(exc.errors())[:1000]}},
    )


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
    log.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error",
                           "message": "Something went wrong inside the application.",
                           "hint": "Check the console window for details.",
                           "technical": f"{type(exc).__name__}: {exc}"}},
    )


def _open_browser(url: str, delay: float = 1.5) -> None:
    threading.Timer(delay, lambda: webbrowser.open(url)).start()


def run() -> None:
    """Launch the local server (used by run.bat / `python -m app.main`)."""
    import uvicorn
    url = f"http://{'localhost' if HOST in {'0.0.0.0', '127.0.0.1'} else HOST}:{PORT}"
    if "--no-browser" not in sys.argv:
        _open_browser(url)
    banner = (
        "\n" + "=" * 62 + "\n"
        f"  {APP_NAME}  v{APP_VERSION}\n"
        f"  {APP_SUBTITLE}\n"
        + "=" * 62 + "\n"
        f"  Open in your browser:  {url}\n"
        "  Keep this window open while you use the app.\n"
        "  Press Ctrl+C to stop.\n"
        + "=" * 62 + "\n"
    )
    print(banner, flush=True)
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning", access_log=False)


if __name__ == "__main__":
    run()
