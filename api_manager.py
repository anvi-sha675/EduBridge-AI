import time
import hashlib
import json
import os
from datetime import datetime, date
from typing import Tuple, Optional

# Usage limits (free tier)
LIMITS = {
    "gemini":     {"rpm": 15,  "rpd": 1500, "tpd": 1_000_000},
    "groq":       {"rpm": 30,  "rpd": 14400, "tpd": 500_000},
    "huggingface":{"rpm": 10,  "rpd": 1000,  "tpd": None},
}

# In-memory state
_usage = {
    "gemini":      {"requests_today": 0, "tokens_today": 0, "last_reset": str(date.today()), "last_call": 0.0},
    "groq":        {"requests_today": 0, "tokens_today": 0, "last_reset": str(date.today()), "last_call": 0.0},
    "huggingface": {"requests_today": 0, "tokens_today": 0, "last_reset": str(date.today()), "last_call": 0.0},
}

# Simple in-memory question cache
_cache: dict = {}
CACHE_MAX = 100  # keep last 100 answers


def _reset_if_new_day(api: str):
    """Reset daily counters if it's a new day."""
    today = str(date.today())
    if _usage[api]["last_reset"] != today:
        _usage[api]["requests_today"] = 0
        _usage[api]["tokens_today"] = 0
        _usage[api]["last_reset"] = today


def _cache_key(question: str, topic: str, language: str = ""):
    raw = f"{question.strip().lower()}|{topic}|{language}"
    return hashlib.md5(raw.encode()).hexdigest()


def get_cached(question: str, topic: str, language: str = ""):
    key = _cache_key(question, topic, language)
    return _cache.get(key)


def store_cache(question: str, topic: str, answer: str, language: str = ""):
    """Store answer in cache, evict oldest if full."""
    if len(_cache) >= CACHE_MAX:
        oldest = next(iter(_cache))
        del _cache[oldest]
    key = _cache_key(question, topic, language)
    _cache[key] = answer


def estimate_tokens(text: str) -> int:
    """Rough token estimate: ~4 chars per token."""
    return max(1, len(text) // 4)


def can_use_api(api: str) -> Tuple[bool, str]:
    """
    Check if an API can be called right now.
    Returns (can_use: bool, reason: str)
    """
    _reset_if_new_day(api)
    u = _usage[api]
    lim = LIMITS[api]

    # Daily request limit
    if u["requests_today"] >= lim["rpd"]:
        return False, f"{api} daily limit reached ({lim['rpd']} requests/day)"

    # Daily token limit
    if lim["tpd"] and u["tokens_today"] >= lim["tpd"]:
        return False, f"{api} daily token limit reached"

    # Rate limit — only enforce if we have made at least one call
    if u["last_call"] > 0.0:
        min_gap = 60.0 / lim["rpm"]
        elapsed = time.time() - u["last_call"]
        if elapsed < min_gap:
            wait = round(min_gap - elapsed, 1)
            return False, f"{api} rate limit: wait {wait}s"

    return True, "ok"


def record_usage(api: str, input_text: str, output_text: str):
    """Record a successful API call."""
    _reset_if_new_day(api)
    tokens = estimate_tokens(input_text) + estimate_tokens(output_text)
    _usage[api]["requests_today"] += 1
    _usage[api]["tokens_today"] += tokens
    _usage[api]["last_call"] = time.time()


def get_best_api(gemini_key: str = "", groq_key: str = "") -> Tuple[str, str]:
    """
    Pick the best available API right now.
    Priority: Gemini → Groq → offline
    Returns (api_name, reason)
    """
    if gemini_key:
        ok, reason = can_use_api("gemini")
        if ok:
            return "gemini", "Primary AI"

    if groq_key:
        ok, reason = can_use_api("groq")
        if ok:
            return "groq", "Backup AI"

    return "offline", "All APIs at limit — using offline mode"


def get_usage_stats() -> dict:
    """Return current usage stats for all APIs."""
    stats = {}
    for api in ["gemini", "groq", "huggingface"]:
        _reset_if_new_day(api)
        u = _usage[api]
        lim = LIMITS[api]
        stats[api] = {
            "requests_today": u["requests_today"],
            "rpd_limit": lim["rpd"],
            "requests_pct": round((u["requests_today"] / lim["rpd"]) * 100, 1),
            "tokens_today": u["tokens_today"],
            "tpd_limit": lim["tpd"],
            "tokens_pct": round((u["tokens_today"] / lim["tpd"]) * 100, 1) if lim["tpd"] else 0,
            "last_reset": u["last_reset"],
        }
    stats["cache"] = {
        "size": len(_cache),
        "max": CACHE_MAX,
        "pct": round((len(_cache) / CACHE_MAX) * 100, 1)
    }
    return stats


def wait_for_rate_limit(api: str):
    """Block until rate limit clears (max 4s wait)."""
    lim = LIMITS[api]
    min_gap = 60.0 / lim["rpm"]
    elapsed = time.time() - _usage[api]["last_call"]
    wait = min_gap - elapsed
    if 0 < wait <= 4:
        time.sleep(wait)