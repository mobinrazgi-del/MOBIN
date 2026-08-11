"""Deterministic, rule-based title pattern detection.

No AI, no model calls - just keyword and regex rules. The output is described
in the UI as *observed patterns*: the app never claims these patterns caused a
video's performance.
"""
from __future__ import annotations

import re
from typing import Any

# Each pattern: key -> (display label, keyword list, regex list)
_PATTERNS: dict[str, tuple[str, list[str], list[str]]] = {
    "curiosity": ("Curiosity", [
        "secret", "secrets", "hidden", "truth", "revealed", "reveal", "nobody",
        "no one", "you won't believe", "shocking", "surprising", "mystery",
        "what happens", "what happened", "why", "actually", "really", "exposed",
        "untold", "unknown", "finally",
    ], [r"\bthis is (?:what|why|how)\b", r"\byou (?:didn'?t|never) know\b"]),

    "challenge": ("Challenge", [
        "challenge", "challenged", "24 hours", "24 hour", "survive", "surviving",
        "i tried", "we tried", "attempt", "attempting", "vs", "versus", "battle",
        "competition", "contest", "test", "testing", "experiment", "dare",
        "last to", "first to", "beat", "record",
    ], [r"\b\d+\s*(?:hours?|days?|weeks?|months?)\s+(?:in|at|with|inside)\b"]),

    "survival": ("Survival", [
        "survive", "survived", "surviving", "survival", "stranded", "trapped",
        "escape", "escaped", "danger", "dangerous", "extreme", "alone",
        "wilderness", "desert", "jungle", "storm", "disaster", "emergency",
        "rescue", "life or death", "risky",
    ], []),

    "time": ("Time Constraint", [
        "24 hours", "48 hours", "72 hours", "in a day", "in one day", "overnight",
        "in a week", "in a month", "in a year", "minutes", "seconds", "fast",
        "quick", "quickly", "instantly", "deadline", "before", "speedrun",
    ], [r"\b\d+\s*(?:sec|second|min|minute|hour|hr|day|week|month|year)s?\b",
        r"\bin\s+(?:under\s+)?\d+\b"]),

    "location": ("Location", [
        "country", "city", "island", "abandoned", "world", "worlds", "america",
        "japan", "china", "india", "europe", "africa", "russia", "dubai",
        "london", "paris", "tokyo", "new york", "border", "village", "town",
        "everest", "amazon", "antarctica", "underground", "north korea",
    ], [r"\bin\s+(?:the\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b"]),

    "food": ("Food", [
        "food", "eat", "eating", "ate", "cook", "cooking", "cooked", "recipe",
        "meal", "restaurant", "street food", "pizza", "burger", "chicken",
        "rice", "cake", "chocolate", "diet", "fasting", "hungry", "taste",
        "tasting", "kitchen", "chef", "breakfast", "lunch", "dinner", "snack",
    ], []),

    "person": ("Person", [
        "i ", "i'm", "my", "me", "we", "our", "he", "she", "they", "him", "her",
        "man", "woman", "boy", "girl", "kid", "guy", "people", "someone",
        "stranger", "friend", "family", "mom", "dad", "brother", "sister",
        "millionaire", "billionaire", "celebrity", "youtuber",
    ], []),

    "result": ("Result Oriented", [
        "how to", "tutorial", "guide", "tips", "learn", "step by step", "results",
        "result", "before and after", "transformation", "improve", "fix", "solve",
        "master", "grow", "build", "make money", "earn", "success", "worked",
        "failed", "mistakes", "review",
    ], [r"\bhow\s+i\b", r"\bthe\s+best\s+way\b"]),

    "emotional": ("Emotional", [
        "amazing", "incredible", "unbelievable", "insane", "crazy", "epic",
        "worst", "best", "terrible", "awful", "beautiful", "perfect", "heartbreaking",
        "emotional", "cried", "crying", "love", "hate", "scary", "terrifying",
        "hilarious", "funny", "wow", "omg", "obsessed", "painful",
    ], []),

    "superlative": ("Superlative", [
        "best", "worst", "biggest", "smallest", "fastest", "slowest", "richest",
        "poorest", "strongest", "hardest", "easiest", "most", "least", "ultimate",
        "greatest", "top", "number 1", "#1", "ever", "of all time",
    ], []),

    "urgency": ("Urgency", [
        "now", "today", "right now", "immediately", "hurry", "last chance",
        "don't miss", "before it's too late", "urgent", "breaking", "just",
        "new", "finally", "update", "2024", "2025", "2026",
    ], []),

    "negative": ("Negative Framing", [
        "don't", "dont", "never", "stop", "avoid", "mistake", "mistakes", "wrong",
        "bad", "fail", "failed", "failure", "problem", "warning", "danger",
        "worst", "quit", "regret", "scam", "lie", "lies", "fake",
    ], []),

    "listicle": ("List Format", [], [r"^\s*\d+\s+\w+", r"\btop\s+\d+\b",
                                      r"\b\d+\s+(?:ways|things|tips|reasons|facts|steps|rules)\b"]),
}

_QUESTION_WORDS = {"what", "why", "how", "when", "where", "who", "which", "can",
                   "does", "do", "is", "are", "should", "will", "would"}

_EMOJI_RE = re.compile(
    "[" "\U0001F300-\U0001FAFF" "\U00002700-\U000027BF" "\U0001F000-\U0001F2FF"
    "\U00002600-\U000026FF" "]", flags=re.UNICODE)


def analyze_title(title: str | None) -> dict[str, Any]:
    """Return structural stats plus a list of observed patterns for a title."""
    if not title or not title.strip():
        return {"available": False, "patterns": [], "stats": {},
                "note": "No title available"}

    text = title.strip()
    lowered = " " + text.lower() + " "
    words = [w for w in re.split(r"\s+", text) if w]
    numbers = re.findall(r"\d+(?:[.,]\d+)?", text)
    caps_words = [w for w in words if len(w) > 2 and w.isupper()]
    emojis = _EMOJI_RE.findall(text)

    patterns: list[dict[str, Any]] = []
    for key, (label, keywords, regexes) in _PATTERNS.items():
        hits: list[str] = []
        for kw in keywords:
            needle = kw if kw.endswith(" ") else kw + " "
            if kw.startswith("i ") or kw == "i ":
                if re.search(r"\bi\b", lowered):
                    hits.append("i")
                continue
            if needle in lowered or (" " + kw) in lowered:
                hits.append(kw.strip())
        for rx in regexes:
            match = re.search(rx, text, flags=re.IGNORECASE)
            if match:
                hits.append(match.group(0).strip())
        if hits:
            patterns.append({
                "key": key,
                "label": label,
                "evidence": sorted(set(h for h in hits if h))[:5],
            })

    is_question = text.rstrip().endswith("?") or (
        words and words[0].lower().strip("\"'") in _QUESTION_WORDS)
    if is_question:
        patterns.insert(0, {"key": "question", "label": "Question",
                            "evidence": ["ends with ?" if text.rstrip().endswith("?")
                                         else words[0]]})
    if numbers:
        patterns.insert(0, {"key": "numbers", "label": "Contains Numbers",
                            "evidence": numbers[:5]})
    if caps_words:
        patterns.append({"key": "caps", "label": "Capitalised Emphasis",
                         "evidence": caps_words[:5]})
    if emojis:
        patterns.append({"key": "emoji", "label": "Emoji",
                         "evidence": emojis[:5]})

    stats = {
        "character_count": len(text),
        "word_count": len(words),
        "number_count": len(numbers),
        "uppercase_words": len(caps_words),
        "emoji_count": len(emojis),
        "is_question": is_question,
        "has_brackets": bool(re.search(r"[\[\(\{].+?[\]\)\}]", text)),
        "has_pipe_or_dash": bool(re.search(r"[|\-–—]", text)),
        "avg_word_length": round(sum(len(w) for w in words) / len(words), 2) if words else 0,
        "length_band": ("short" if len(text) < 40
                        else "medium" if len(text) <= 70 else "long"),
    }

    return {
        "available": True,
        "title": text,
        "patterns": patterns,
        "stats": stats,
        "note": "Observed patterns detected by fixed keyword rules. These describe "
                "the wording only - they are not a claim about why the video performed.",
    }


def aggregate_title_patterns(titles: list[str | None]) -> dict[str, Any]:
    """Count how often each pattern appears across a channel's titles."""
    counts: dict[str, dict[str, Any]] = {}
    analysed = 0
    lengths: list[int] = []
    for title in titles:
        result = analyze_title(title)
        if not result["available"]:
            continue
        analysed += 1
        lengths.append(result["stats"]["character_count"])
        for pattern in result["patterns"]:
            entry = counts.setdefault(pattern["key"],
                                      {"label": pattern["label"], "count": 0})
            entry["count"] += 1
    ranked = sorted(
        ({"key": k, "label": v["label"], "count": v["count"],
          "share": round(v["count"] / analysed * 100, 1) if analysed else 0}
         for k, v in counts.items()),
        key=lambda x: x["count"], reverse=True)
    return {
        "analyzed_titles": analysed,
        "avg_title_length": round(sum(lengths) / len(lengths), 1) if lengths else None,
        "patterns": ranked,
    }
