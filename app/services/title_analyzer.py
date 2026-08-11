"""شناسایی قطعی و قاعده‌محور الگوهای عنوان.

بدون هوش مصنوعی و بدون فراخوانی مدل — فقط قواعد کلیدواژه‌ای و عبارت باقاعده.
خروجی در رابط کاربری با عنوان *الگوهای مشاهده‌شده* نمایش داده می‌شود: برنامه
هرگز ادعا نمی‌کند این الگوها باعث عملکرد ویدیو شده‌اند. قواعد هم عنوان‌های
فارسی و هم انگلیسی را پوشش می‌دهند.
"""
from __future__ import annotations

import re
from typing import Any

# هر الگو: کلید -> (برچسب نمایشی، فهرست کلیدواژه، فهرست عبارت باقاعده)
_PATTERNS: dict[str, tuple[str, list[str], list[str]]] = {
    "curiosity": ("کنجکاوی", [
        "secret", "secrets", "hidden", "truth", "revealed", "reveal", "nobody",
        "no one", "you won't believe", "shocking", "surprising", "mystery",
        "what happens", "what happened", "why", "actually", "really", "exposed",
        "untold", "unknown", "finally",
    
        # کلیدواژه‌های فارسی
        "راز", "رازهای", "پنهان", "حقیقت", "افشا", "فاش", "هیچ‌کس", "باورنکردنی", "شوکه", "عجیب", "معما", "چه شد", "چرا", "واقعاً", "ناگفته", "بالاخره",
    ], [r"\bthis is (?:what|why|how)\b", r"\byou (?:didn'?t|never) know\b"]),

    "challenge": ("چالش", [
        "challenge", "challenged", "24 hours", "24 hour", "survive", "surviving",
        "i tried", "we tried", "attempt", "attempting", "vs", "versus", "battle",
        "competition", "contest", "test", "testing", "experiment", "dare",
        "last to", "first to", "beat", "record",
    
        # کلیدواژه‌های فارسی
        "چالش", "۲۴ ساعت", "24 ساعت", "زنده موندم", "امتحان کردم", "تست", "آزمایش", "مسابقه", "رقابت", "نبرد", "در برابر", "رکورد",
    ], [r"\b\d+\s*(?:hours?|days?|weeks?|months?)\s+(?:in|at|with|inside)\b"]),

    "survival": ("بقا و خطر", [
        "survive", "survived", "surviving", "survival", "stranded", "trapped",
        "escape", "escaped", "danger", "dangerous", "extreme", "alone",
        "wilderness", "desert", "jungle", "storm", "disaster", "emergency",
        "rescue", "life or death", "risky",
    
        # کلیدواژه‌های فارسی
        "بقا", "زنده موندن", "زنده ماندن", "گیر افتادم", "فرار", "خطر", "خطرناک", "تنها", "جنگل", "بیابان", "طوفان", "نجات", "مرگ",
    ], []),

    "time": ("محدودیت زمانی", [
        "24 hours", "48 hours", "72 hours", "in a day", "in one day", "overnight",
        "in a week", "in a month", "in a year", "minutes", "seconds", "fast",
        "quick", "quickly", "instantly", "deadline", "before", "speedrun",
    
        # کلیدواژه‌های فارسی
        "۲۴ ساعت", "48 ساعت", "۴۸ ساعت", "یک روزه", "یک هفته", "یک ماه", "یک سال", "دقیقه", "ثانیه", "سریع", "فوری", "شبانه",
    ], [r"\b\d+\s*(?:sec|second|min|minute|hour|hr|day|week|month|year)s?\b",
        r"\bin\s+(?:under\s+)?\d+\b"]),

    "location": ("مکان", [
        "country", "city", "island", "abandoned", "world", "worlds", "america",
        "japan", "china", "india", "europe", "africa", "russia", "dubai",
        "london", "paris", "tokyo", "new york", "border", "village", "town",
        "everest", "amazon", "antarctica", "underground", "north korea",
    
        # کلیدواژه‌های فارسی
        "ایران", "تهران", "دبی", "ترکیه", "استانبول", "آمریکا", "ژاپن", "چین", "هند", "اروپا", "شهر", "روستا", "جزیره", "متروکه", "دنیا", "جهان",
    ], [r"\bin\s+(?:the\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b"]),

    "food": ("غذا", [
        "food", "eat", "eating", "ate", "cook", "cooking", "cooked", "recipe",
        "meal", "restaurant", "street food", "pizza", "burger", "chicken",
        "rice", "cake", "chocolate", "diet", "fasting", "hungry", "taste",
        "tasting", "kitchen", "chef", "breakfast", "lunch", "dinner", "snack",
    
        # کلیدواژه‌های فارسی
        "غذا", "خوردن", "خوردم", "آشپزی", "پختم", "دستور پخت", "رستوران", "کباب", "پیتزا", "برگر", "شیرینی", "شکلات", "رژیم", "صبحانه", "ناهار", "شام",
    ], []),

    "person": ("اشخاص", [
        "i ", "i'm", "my", "me", "we", "our", "he", "she", "they", "him", "her",
        "man", "woman", "boy", "girl", "kid", "guy", "people", "someone",
        "stranger", "friend", "family", "mom", "dad", "brother", "sister",
        "millionaire", "billionaire", "celebrity", "youtuber",
    
        # کلیدواژه‌های فارسی
        "من", "ما", "او", "مامان", "بابا", "برادر", "خواهر", "دوست", "خانواده", "مرد", "زن", "دختر", "پسر", "بچه", "میلیاردر", "یوتیوبر",
    ], []),

    "result": ("نتیجه‌محور", [
        "how to", "tutorial", "guide", "tips", "learn", "step by step", "results",
        "result", "before and after", "transformation", "improve", "fix", "solve",
        "master", "grow", "build", "make money", "earn", "success", "worked",
        "failed", "mistakes", "review",
    
        # کلیدواژه‌های فارسی
        "چطور", "چگونه", "آموزش", "راهنما", "نکته", "نکات", "قدم به قدم", "نتیجه", "قبل و بعد", "درست کردم", "ساختم", "پول درآوردن", "درآمد", "موفقیت", "اشتباه", "بررسی",
    ], [r"\bhow\s+i\b", r"\bthe\s+best\s+way\b"]),

    "emotional": ("احساسی", [
        "amazing", "incredible", "unbelievable", "insane", "crazy", "epic",
        "worst", "best", "terrible", "awful", "beautiful", "perfect", "heartbreaking",
        "emotional", "cried", "crying", "love", "hate", "scary", "terrifying",
        "hilarious", "funny", "wow", "omg", "obsessed", "painful",
    
        # کلیدواژه‌های فارسی
        "فوق‌العاده", "باورنکردنی", "دیوانه‌وار", "عجیب", "بدترین", "بهترین", "زیبا", "عالی", "گریه", "عاشق", "متنفر", "ترسناک", "خنده‌دار",
    ], []),

    "superlative": ("صفت برترین", [
        "best", "worst", "biggest", "smallest", "fastest", "slowest", "richest",
        "poorest", "strongest", "hardest", "easiest", "most", "least", "ultimate",
        "greatest", "top", "number 1", "#1", "ever", "of all time",
    
        # کلیدواژه‌های فارسی
        "بهترین", "بدترین", "بزرگ‌ترین", "کوچک‌ترین", "سریع‌ترین", "ثروتمندترین", "قوی‌ترین", "سخت‌ترین", "آسان‌ترین", "برترین", "تاپ", "تمام دوران",
    ], []),

    "urgency": ("فوریت", [
        "now", "today", "right now", "immediately", "hurry", "last chance",
        "don't miss", "before it's too late", "urgent", "breaking", "just",
        "new", "finally", "update", "2024", "2025", "2026",
    
        # کلیدواژه‌های فارسی
        "الان", "امروز", "همین حالا", "فوری", "عجله", "آخرین فرصت", "از دست نده", "جدید", "بالاخره", "به‌روزرسانی", "۱۴۰۳", "۱۴۰۴", "۱۴۰۵",
    ], []),

    "negative": ("قاب منفی", [
        "don't", "dont", "never", "stop", "avoid", "mistake", "mistakes", "wrong",
        "bad", "fail", "failed", "failure", "problem", "warning", "danger",
        "worst", "quit", "regret", "scam", "lie", "lies", "fake",
    
        # کلیدواژه‌های فارسی
        "نکن", "نکنید", "هرگز", "متوقف", "دوری", "اشتباه", "غلط", "بد", "شکست", "مشکل", "هشدار", "خطر", "پشیمان", "کلاهبرداری", "دروغ", "تقلبی",
    ], []),

    "listicle": ("فهرستی", [], [r"^\s*\d+\s+\w+", r"\btop\s+\d+\b",
                                      r"\b\d+\s+(?:ways|things|tips|reasons|facts|steps|rules)\b"]),
}

_QUESTION_WORDS = {"what", "why", "how", "when", "where", "who", "which", "can",
                   "does", "do", "is", "are", "should", "will", "would",
                   # واژه‌های پرسشی فارسی
                   "چرا", "چطور", "چگونه", "چه", "چی", "کی", "کجا", "کدام",
                   "آیا", "چند", "چقدر"}

_EMOJI_RE = re.compile(
    "[" "\U0001F300-\U0001FAFF" "\U00002700-\U000027BF" "\U0001F000-\U0001F2FF"
    "\U00002600-\U000026FF" "]", flags=re.UNICODE)


def analyze_title(title: str | None) -> dict[str, Any]:
    """بازگرداندن آمار ساختاری عنوان به‌همراه فهرست الگوهای مشاهده‌شده."""
    if not title or not title.strip():
        return {"available": False, "patterns": [], "stats": {},
                "note": "عنوانی موجود نیست"}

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

    is_question = text.rstrip().endswith(("?", "؟")) or (
        words and words[0].lower().strip("\"'«»") in _QUESTION_WORDS)
    if is_question:
        patterns.insert(0, {"key": "question", "label": "پرسشی",
                            "evidence": ["پایان با علامت سؤال" if text.rstrip().endswith(("?", "؟"))
                                         else words[0]]})
    if numbers:
        patterns.insert(0, {"key": "numbers", "label": "دارای عدد",
                            "evidence": numbers[:5]})
    if caps_words:
        patterns.append({"key": "caps", "label": "تأکید با حروف بزرگ",
                         "evidence": caps_words[:5]})
    if emojis:
        patterns.append({"key": "emoji", "label": "ایموجی",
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
        "note": "الگوهای مشاهده‌شده بر پایه قواعد ثابت کلیدواژه‌ای. این‌ها فقط شیوه نگارش "
                "عنوان را توصیف می‌کنند و ادعایی درباره دلیل عملکرد ویدیو نیستند.",
    }


def aggregate_title_patterns(titles: list[str | None]) -> dict[str, Any]:
    """شمارش اینکه هر الگو چند بار در عنوان‌های یک کانال دیده می‌شود."""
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
