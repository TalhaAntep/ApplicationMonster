import json
import logging
import time
import urllib.request
import urllib.error
import os

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Provider call functions
# ─────────────────────────────────────────────────────────────────────────────

def call_gemini(prompt: str, json_mode: bool = False) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not set")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent?key={api_key}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    if json_mode:
        payload["generationConfig"] = {"responseMimeType": "application/json"}

    req = urllib.request.Request(
        url, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        res = json.loads(response.read().decode("utf-8"))
        candidates = res.get("candidates", [])
        if not candidates:
            raise ValueError(f"No candidates: {res}")
        return candidates[0]["content"]["parts"][0]["text"]


def call_groq(prompt: str, json_mode: bool = False, model: str = "llama-3.1-8b-instant", supports_json_mode: bool = True) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY not set")

    payload = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if json_mode and supports_json_mode:
        payload["response_format"] = {"type": "json_object"}

    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0"
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))["choices"][0]["message"]["content"]


def call_openrouter(prompt: str, json_mode: bool = False, model: str = "meta-llama/llama-3.1-8b-instruct:free") -> str:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY not set")

    payload = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
            "HTTP-Referer": "http://localhost:8000",
            "X-Title": "Job Scout"
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=60) as response:
        res = json.loads(response.read().decode("utf-8"))
        return res["choices"][0]["message"]["content"]


# ─────────────────────────────────────────────────────────────────────────────
# Provider chain ordered by: highest daily quota first, best quality first
#
# Groq daily limits (free):
#   llama-3.1-8b-instant : 14,400 RPD  ← Primary workhorse
#   gemma2-9b-it         :  7,000 RPD  ← Secondary
#   llama-3.3-70b        :    500 RPD  ← High quality, lower quota
#
# OpenRouter free: 50 RPD base, 1,000 RPD after $10 lifetime spend
# Gemini free: generous RPD, good quality
# ─────────────────────────────────────────────────────────────────────────────

_PROVIDERS = [
    # Highest daily quota first — Groq small-fast models
    ("Groq/llama-3.1-8b",    lambda p, j: call_groq(p, j, model="llama-3.1-8b-instant",      supports_json_mode=True)),
    ("Groq/gemma2-9b",       lambda p, j: call_groq(p, j, model="gemma2-9b-it",              supports_json_mode=True)),
    # Gemini — good quality + generous daily quota
    ("Gemini",               lambda p, j: call_gemini(p, j)),
    # Groq high quality (lower RPD)
    ("Groq/llama-3.3-70b",  lambda p, j: call_groq(p, j, model="llama-3.3-70b-versatile",   supports_json_mode=True)),
    ("Groq/llama-3.1-70b",  lambda p, j: call_groq(p, j, model="llama-3.1-70b-versatile",   supports_json_mode=True)),
    # OpenRouter free models — confirmed working slugs
    ("OpenRouter/llama-3.2-3b",  lambda p, j: call_openrouter(p, j, model="meta-llama/llama-3.2-3b-instruct:free")),
    ("OpenRouter/llama-3.1-8b",  lambda p, j: call_openrouter(p, j, model="meta-llama/llama-3.1-8b-instruct:free")),
    ("OpenRouter/gemma-3-1b",    lambda p, j: call_openrouter(p, j, model="google/gemma-3-1b-it:free")),
    ("OpenRouter/gemma-3-4b",    lambda p, j: call_openrouter(p, j, model="google/gemma-3-4b-it:free")),
    ("OpenRouter/phi-3-mini",    lambda p, j: call_openrouter(p, j, model="microsoft/phi-3-mini-128k-instruct:free")),
]


def _is_rate_limit(exc: Exception) -> bool:
    """Returns True if the exception is a 429 rate limit error."""
    msg = str(exc)
    return "429" in msg or "Too Many Requests" in msg or "rate_limit" in msg.lower()


def generate_content_with_fallback(prompt: str, json_mode: bool = False, max_retry_wait: int = 20) -> str:
    """
    Tries each provider in order. If a provider returns 429, waits and retries
    that same provider once before moving on. This ensures rate-limited providers
    are given a chance to recover instead of permanently skipping them.
    """
    errors = []
    for name, func in _PROVIDERS:
        for attempt in range(2):  # Up to 2 attempts per provider (retry on 429)
            try:
                logger.info(f"Attempting LLM call: {name} (attempt {attempt+1})")
                result = func(prompt, json_mode)
                return result
            except Exception as e:
                if _is_rate_limit(e) and attempt == 0:
                    wait = max_retry_wait
                    logger.warning(f"{name} rate limited (429). Waiting {wait}s before retry...")
                    time.sleep(wait)
                    continue  # retry same provider
                else:
                    err_msg = f"{name}: {str(e)}"
                    logger.warning(f"Failed: {err_msg}")
                    errors.append(err_msg)
                    break  # move to next provider

    raise RuntimeError(f"All LLM providers exhausted. Details:\n" + "\n".join(errors))
