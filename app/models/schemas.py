"""Typed data structures shared across the application.

The central idea is the :class:`Metric`: every number the UI shows carries a
*quality* flag so the interface can visually separate raw YouTube data from
values this app derived, and so missing data is never silently invented.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Optional


class Quality(str, Enum):
    """Provenance of a single metric value."""

    COLLECTED = "collected"       # straight from yt-dlp / YouTube
    CALCULATED = "calculated"     # deterministic math on collected data
    ESTIMATED = "estimated"       # model-based approximation (e.g. revenue)
    UNAVAILABLE = "unavailable"   # not obtainable -> UI shows "N/A"


class URLKind(str, Enum):
    CHANNEL = "channel"
    VIDEO = "video"
    PLAYLIST = "playlist"
    UNKNOWN = "unknown"


@dataclass
class Metric:
    """A single displayable metric with provenance."""

    key: str
    label: str
    value: Any = None
    quality: Quality = Quality.UNAVAILABLE
    unit: str = ""
    note: str = ""

    def __post_init__(self) -> None:
        if self.value is None and self.quality != Quality.UNAVAILABLE:
            self.quality = Quality.UNAVAILABLE

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["quality"] = self.quality.value
        return d


def collected(key: str, label: str, value: Any, unit: str = "", note: str = "") -> Metric:
    return Metric(key, label, value,
                  Quality.COLLECTED if value is not None else Quality.UNAVAILABLE,
                  unit, note)


def calculated(key: str, label: str, value: Any, unit: str = "", note: str = "") -> Metric:
    return Metric(key, label, value,
                  Quality.CALCULATED if value is not None else Quality.UNAVAILABLE,
                  unit, note)


def estimated(key: str, label: str, value: Any, unit: str = "", note: str = "") -> Metric:
    return Metric(key, label, value,
                  Quality.ESTIMATED if value is not None else Quality.UNAVAILABLE,
                  unit, note)


def unavailable(key: str, label: str, note: str = "") -> Metric:
    return Metric(key, label, None, Quality.UNAVAILABLE, "", note)


@dataclass
class ExtractionError(Exception):
    """A human-readable extraction failure plus the raw detail for debugging."""

    code: str
    message: str
    hint: str = ""
    technical: str = ""

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.message

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "hint": self.hint,
            "technical": self.technical,
        }


@dataclass
class JobStep:
    key: str
    label: str
    status: str = "pending"   # pending | active | done | failed | skipped
    detail: str = ""


@dataclass
class Job:
    id: str
    url: str
    status: str = "queued"    # queued | running | done | failed
    kind: str = URLKind.UNKNOWN.value
    steps: list[JobStep] = field(default_factory=list)
    progress: float = 0.0
    result: Optional[dict[str, Any]] = None
    error: Optional[dict[str, Any]] = None
    created_at: str = ""
    finished_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "url": self.url,
            "status": self.status,
            "kind": self.kind,
            "steps": [asdict(s) for s in self.steps],
            "progress": round(self.progress, 3),
            "result": self.result,
            "error": self.error,
            "created_at": self.created_at,
            "finished_at": self.finished_at,
        }
