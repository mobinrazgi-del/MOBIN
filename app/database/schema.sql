-- YouTube Competitor Analyzer - local SQLite schema (v1)
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS competitors (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id        TEXT UNIQUE,
    display_name      TEXT NOT NULL,       -- user editable
    channel_name      TEXT,                -- as reported by YouTube
    channel_url       TEXT,
    handle            TEXT,
    description       TEXT,
    avatar_url        TEXT,
    banner_url        TEXT,
    subscriber_count  INTEGER,
    total_views       INTEGER,
    video_count       INTEGER,
    created_date      TEXT,
    country           TEXT,
    is_verified       INTEGER,             -- 0/1/NULL(unknown)
    custom_rpm        REAL,                -- NULL -> use global RPM
    source_url        TEXT,
    first_analyzed_at TEXT,
    last_analyzed_at  TEXT,
    raw_json          TEXT                 -- full extractor payload
);

CREATE TABLE IF NOT EXISTS videos (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor_id  INTEGER REFERENCES competitors(id) ON DELETE CASCADE,
    video_id       TEXT NOT NULL,
    title          TEXT,
    url            TEXT,
    upload_date    TEXT,                   -- ISO 'YYYY-MM-DD' when known
    timestamp      INTEGER,
    duration       INTEGER,                -- seconds
    view_count     INTEGER,
    like_count     INTEGER,
    comment_count  INTEGER,
    thumbnail_url  TEXT,
    channel_name   TEXT,
    channel_id     TEXT,
    description    TEXT,
    tags_json      TEXT,
    categories_json TEXT,
    is_short       INTEGER,                -- 0/1
    live_status    TEXT,
    availability   TEXT,
    views_per_day  REAL,
    fetched_at     TEXT,
    detail_level   TEXT,                   -- 'flat' | 'full'
    raw_json       TEXT,
    UNIQUE(competitor_id, video_id)
);

CREATE INDEX IF NOT EXISTS idx_videos_competitor ON videos(competitor_id);
CREATE INDEX IF NOT EXISTS idx_videos_video_id  ON videos(video_id);

-- Snapshot of computed channel metrics at analysis time.
CREATE TABLE IF NOT EXISTS metrics_snapshots (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor_id INTEGER REFERENCES competitors(id) ON DELETE CASCADE,
    created_at    TEXT,
    metrics_json  TEXT
);
CREATE INDEX IF NOT EXISTS idx_snapshots_competitor ON metrics_snapshots(competitor_id);

-- Standalone video analyses (video URL pasted directly).
CREATE TABLE IF NOT EXISTS analyzed_videos (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id      TEXT UNIQUE,
    competitor_id INTEGER REFERENCES competitors(id) ON DELETE SET NULL,
    title         TEXT,
    url           TEXT,
    analyzed_at   TEXT,
    raw_json      TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- Rolling log of extraction attempts, for the error/debug panel.
CREATE TABLE IF NOT EXISTS extraction_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT,
    url        TEXT,
    kind       TEXT,
    status     TEXT,
    message    TEXT,
    technical  TEXT
);
