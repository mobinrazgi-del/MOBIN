# YouTube Competitor Analyzer — Version 1

A **local** desktop-style research dashboard for analyzing YouTube channels and videos.
Paste a URL, click Analyze, explore the data, export it. Everything runs on your own
computer — no cloud backend, no account login, no paid APIs.

![status](https://img.shields.io/badge/version-1.0.0-6d8cff) ![local](https://img.shields.io/badge/data-100%25%20local-31d0a5)

---

## Quick start (Windows)

1. **Double-click `run.bat`**
2. Wait for the first-run setup (creates a local Python environment and installs packages — once only)
3. Your browser opens at **http://localhost:8420**
4. Paste a YouTube channel or video URL
5. Click **Analyze**

Keep the black console window open while you use the app. Close it (or press Ctrl+C) to stop.

> On macOS / Linux use `./run.sh` instead.

### What you need installed
`run.bat` checks for these and tells you if something is missing:

| Tool | Required? | Purpose |
|---|---|---|
| Python 3.10+ | **Yes** | Runs the application |
| yt-dlp | **Yes** | All YouTube data extraction (installed automatically into the local environment) |
| Node.js | Optional | JavaScript runtime yt-dlp can use when YouTube ships new player challenges |
| FFmpeg | Optional | Not needed — this app only reads metadata, never downloads video |

The **Settings / System Status** page shows ✅ / ⚠️ / ❌ for each tool plus detected versions.
The app never installs or updates anything by itself.

---

## What it does

### Add Competitor
Paste any public YouTube URL. The app auto-detects whether it is a **channel**, **video** or
**playlist**, then runs extraction on a background thread with live progress
(`Analyzing URL → Detecting channel → Collecting video data → Calculating metrics → Saving results`).
The interface never freezes.

### Channel analysis
Collects channel name, URL, ID, description, avatar, subscribers, total views, video count,
country and verified status — plus up to **30 recent uploads** (configurable to 200), each with
title, URL, ID, upload date, duration, views, likes, comments, thumbnail, description, tags,
categories and live status.

### Calculated metrics
Average / median / max / min views · views per day · estimated monthly views · average and median
duration · upload frequency · videos per month and week · Shorts vs long-form ratio · engagement,
like and comment rates · views-per-subscriber · recent performance trend (newer half vs older half
of the sample, compared by views/day so older videos' extra accumulation time doesn't skew it).

### Top videos & video table
Top 10 sortable by views, likes, comments, views/day, upload date or duration. The full video table
adds search, filtering (long-form / Shorts / last 30 days / top 25%), column sorting and pagination.

### Video detail page
Full statistics, calculated rates, tags, category, description — plus **Title Analysis**: a
deterministic, rule-based (not AI) pattern detector that tags titles as *Curiosity, Challenge,
Survival, Time Constraint, Location, Food, Person, Result Oriented, Emotional, Superlative,
Urgency, Negative Framing, List Format, Question, Contains Numbers* and more. These are labelled
**observed patterns** — the app never claims they caused a video's performance.

### Compare & Leaderboard
Select any number of saved competitors for a side-by-side metric table (★ marks the strongest value
per metric) with charts for average views, median views, upload frequency, views/day, Shorts ratio
and performance distribution. The leaderboard ranks by any metric independently — there is no
arbitrary single "winner score".

### Revenue mode (optional, off by default)
Enter a **global RPM** or a **per-competitor custom RPM** to see estimated monthly revenue,
revenue per video and revenue efficiency. Currency conversion is manual — **no live exchange rate is
ever fetched**. Every figure is explicitly labelled *Estimated* and is a projection from public view
counts, not YouTube earnings data.

### Export
- **JSON** — complete structured dataset (`export_format: "yca.v1"`): channel facts, every collected
  video, all metrics with their quality flags, title patterns and revenue estimates. Designed to be
  handed to another tool for deeper analysis.
- **CSV (videos)** — one row per video.
- **CSV (summary)** — one row per competitor, with `_collected` / `_calc` / `_est` column suffixes.

Files download through the browser *and* are saved to the `exports/` folder.

---

## Data honesty

Every metric carries one of four internal states, shown as a coloured pill in the UI:

| State | Meaning |
|---|---|
| 🟢 `collected` | Came directly from YouTube via yt-dlp |
| 🔵 `calculated` | Derived by this app from collected data |
| 🟡 `estimated` | Projection based on assumptions you supplied (revenue) |
| ⚪ `unavailable` | Not obtainable — displayed as **N/A** |

**Missing data is never invented and never silently becomes zero.** If YouTube doesn't expose a
like count, the app shows `N/A` and excludes that video from like-rate math rather than treating it
as 0 likes.

---

## Privacy & security

- All data stays in a local SQLite file (`data/analyzer.db`)
- No account login, no credentials, no cookies, no telemetry, no cloud upload
- The only outbound traffic is yt-dlp reading public YouTube pages
- The server binds to `127.0.0.1` (localhost only) by default

---

## Project structure

```
youtube-competitor-analyzer/
├── run.bat                      # Windows launcher (double-click this)
├── run.sh                       # macOS / Linux launcher
├── requirements.txt
├── app/
│   ├── main.py                  # FastAPI app, routes the SPA + error handlers
│   ├── config.py                # Paths, defaults, server settings
│   ├── api/routes.py            # JSON API endpoints
│   ├── models/schemas.py        # Metric/Quality/Job types
│   ├── database/
│   │   ├── schema.sql           # SQLite schema
│   │   ├── db.py                # Connection handling
│   │   └── repository.py        # All SQL lives here
│   ├── services/
│   │   ├── extractor.py         # yt-dlp layer + error translation
│   │   ├── analyzer.py          # Orchestration + background jobs
│   │   ├── metrics.py           # Deterministic metric math
│   │   ├── title_analyzer.py    # Rule-based title patterns
│   │   ├── revenue.py           # RPM-based estimates
│   │   ├── comparison.py        # Compare + leaderboard
│   │   ├── exporter.py          # CSV / JSON export
│   │   └── system_status.py     # Tool detection
│   ├── utils/                   # URL parsing, formatting
│   └── frontend/
│       ├── templates/index.html
│       └── static/css|js/       # Dashboard UI (vanilla JS, no build step)
├── data/                        # SQLite database (git-ignored)
├── exports/                     # Exported files (git-ignored)
└── tests/                       # Test suite + yt-dlp fixtures
```

Concerns are separated: UI, extraction, data processing, database, export and configuration each
live in their own module. No giant single file.

---

## Settings you can tune

| Setting | Default | Notes |
|---|---|---|
| Videos per channel | 30 | Up to 200. Higher = slower, more rate-limit risk |
| Collect full video details | On | Off is much faster but leaves likes/comments/tags as N/A |
| Parallel workers | 4 | 1–8 simultaneous yt-dlp requests |
| Scan Shorts tab | On | Makes the Shorts/long-form split reliable |
| Network timeout | 30s | Per request |
| Revenue mode | Off | Enables RPM-based estimates |

---

## Troubleshooting

**"Could not reach YouTube"** — network, firewall or VPN issue. The error panel's *Technical details*
section shows the raw yt-dlp message.

**"YouTube is rate-limiting this computer"** — wait a few minutes, then lower *Videos per channel*
and *Parallel workers* in Settings.

**Extraction suddenly fails for everything** — YouTube changed something. Update yt-dlp:
```
.venv\Scripts\python.exe -m pip install -U yt-dlp
```
The System Status page warns you when your yt-dlp build is more than 4 months old.

**Likes/comments show N/A** — either the creator hid them, or *Collect full video details* is off.

**Port 8420 already in use** — set a different port before launching: `set YCA_PORT=8500`

---

## Running the tests

```
.venv\Scripts\python.exe -m unittest tests.test_app -v
```

45 tests cover URL parsing, error translation, title analysis, metric math, revenue, the full
extract→store→read pipeline, persistence, comparison, exports and the HTTP API. They use recorded
yt-dlp fixtures, so they run offline and deterministically.

`tests/seed_preview.py` can populate the database with clearly-labelled `SAMPLE` competitors for
interface testing on machines where YouTube is unreachable. The application itself never uses it;
remove them with `python -m tests.seed_preview --clear`.

---

## Known limitations (Version 1)

- **Channel creation date** and **channel-level country** are not exposed by yt-dlp for most
  channels → shown as `N/A`.
- **Metrics reflect the analyzed sample** (recent N uploads), not the entire channel history.
  Estimated monthly views deliberately ignore the back catalogue, so for large channels they are a
  floor rather than a ceiling.
- **Playlists** are detected and handled through the channel path, but are not a first-class feature.
- **Shorts detection** relies on the `/shorts` tab plus a duration fallback (≤60s). A long-form
  video under 60 seconds may be misclassified when the Shorts tab is unavailable.
- **Deep fetch is one request per video** — analyzing 30 videos takes roughly 30–90 seconds
  depending on your connection.
- **Age-restricted, private and members-only videos cannot be analyzed** — the app never signs in.
- **No historical tracking yet.** Re-analyzing replaces the stored video set; metric snapshots are
  kept (last 20 per competitor) but not yet charted over time.
