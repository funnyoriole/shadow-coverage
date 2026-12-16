"""One place that talks to the AI model.

Uses Claude when ANTHROPIC_API_KEY is set (a GitHub secret), otherwise falls
back to Gemini with the brief's own Gemini key. Change the model with the
CLAUDE_MODEL or GEMINI_MODEL environment variables.
"""
import json, os, time
import urllib.request

CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL") or "gemini-flash-latest"


def _post(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **headers}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def _claude(prompt: str, max_tokens: int, key: str) -> str:
    resp = _post(
        "https://api.anthropic.com/v1/messages",
        {"model": CLAUDE_MODEL, "max_tokens": max_tokens, "temperature": 0.2,
         "messages": [{"role": "user", "content": prompt}]},
        {"x-api-key": key, "anthropic-version": "2023-06-01"},
    )
    return "".join(b.get("text", "") for b in resp["content"] if b.get("type") == "text").strip()


def _gemini(prompt: str, max_tokens: int, key: str) -> str:
    resp = _post(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + GEMINI_MODEL + ":generateContent?key=" + key,
        {"contents": [{"parts": [{"text": prompt}]}],
         "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2}},
        {},
    )
    parts = resp["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def call_llm(prompt: str, max_tokens: int, gemini_key_env: str,
             retries: int = 3, wait: int = 60) -> str:
    claude_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if claude_key:
        name, fn, key = f"Claude ({CLAUDE_MODEL})", _claude, claude_key
    else:
        name, fn, key = f"Gemini ({GEMINI_MODEL})", _gemini, os.environ[gemini_key_env]
    print(f"  Using {name}")
    for attempt in range(1, retries + 1):
        try:
            return fn(prompt, max_tokens, key)
        except Exception as e:
            detail = e.read().decode()[:300] if hasattr(e, "read") else ""
            if attempt == retries:
                raise RuntimeError(f"{name} failed: {e} {detail}") from e
            print(f"  Attempt {attempt} failed ({e}) {detail} — retrying in {wait}s...")
            time.sleep(wait)
