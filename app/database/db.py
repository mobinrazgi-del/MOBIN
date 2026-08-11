"""SQLite connection handling.

A single database file lives in ``data/analyzer.db``. Connections are created
per-call (short lived) which keeps threading simple: the analysis workers run
in background threads and each gets its own connection.
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import DB_PATH

_INIT_LOCK = threading.Lock()
_initialised = False
_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def _connect(path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path or DB_PATH), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(path: Path | None = None) -> None:
    """Create tables if they do not exist. Safe to call repeatedly."""
    global _initialised
    with _INIT_LOCK:
        target = path or DB_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        with _connect(target) as conn:
            conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
            conn.commit()
        _initialised = True


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    """Context manager yielding a committed/rolled-back connection."""
    if not _initialised:
        init_db()
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
