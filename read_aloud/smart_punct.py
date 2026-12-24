"""Optional "Smart punctuation": a local Ollama model adds missing punctuation before reading.

Only used when the setting is on and the text actually lacks punctuation. The model may
fix punctuation, capitals and paragraph breaks only: if its answer changes any word, the
original text is kept. Nothing leaves the PC; Ollama runs locally.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request

log = logging.getLogger("read_aloud")

FALLBACK_MODEL = "qwen2.5:3b"
PREFERRED_FAMILIES = ("qwen", "llama", "gemma", "mistral", "phi")
MAX_MODEL_BYTES = 10 * 1024 ** 3
CHUNK_CHARS = 1500

SYSTEM_PROMPT = (
    "You restore punctuation in text that will be read aloud. Add full stops, commas, question marks, "
    "capital letters and paragraph breaks where they belong. Never add, remove, reorder or change any word, "
    "never fix spelling, and never turn words into digits or digits into words: keep 'ten am' as 'ten am'. "
    "Reply with the corrected text only, with no introduction or notes."
)
KEEP_LOADED = "30m"   # keep the model in memory between readings; the first load can take a minute


def warm_up(base_url: str, model: str) -> None:
    """Load the model in the background so the first reading does not wait for it."""
    try:
        _request(f"{base_url}/api/generate", {"model": model, "keep_alive": KEEP_LOADED}, timeout=300)
    except (OSError, ValueError) as exc:
        log.info("smart punctuation: warm-up failed (%s)", exc)


def _request(url: str, body: dict | None = None, timeout: float = 5):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def installed_models(base_url: str) -> list[dict]:
    """Models in the local Ollama, or [] when Ollama is not running."""
    try:
        return _request(f"{base_url}/api/tags").get("models", [])
    except (OSError, ValueError):
        return []


def pick_model(models: list[dict], preferred: str = "") -> str | None:
    """The configured model if installed, else the smallest suitable general chat model."""
    names = {m["name"] for m in models}
    if preferred:
        return preferred if preferred in names else None
    if FALLBACK_MODEL in names:
        return FALLBACK_MODEL
    candidates = [
        m for m in models
        if m["name"].split("/")[-1].startswith(PREFERRED_FAMILIES)
        and "embed" not in m["name"] and m.get("size", 0) <= MAX_MODEL_BYTES
    ]
    return min(candidates, key=lambda m: m.get("size", 0))["name"] if candidates else None


def needs_punctuation(text: str) -> bool:
    """True when the text has (almost) no sentence punctuation for its length."""
    words = len(text.split())
    marks = len(re.findall(r"[.!?]", text))
    return words >= 12 and (marks == 0 or words / marks > 40)


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


def _chunks(text: str) -> list[str]:
    paragraphs = re.split(r"(\n\s*\n)", text)
    chunks, current = [], ""
    for part in paragraphs:
        if len(current) + len(part) > CHUNK_CHARS and current.strip():
            chunks.append(current)
            current = ""
        current += part
    if current.strip():
        chunks.append(current)
    # Paragraph-free text longer than the limit: split on word boundaries.
    out = []
    for chunk in chunks:
        while len(chunk) > CHUNK_CHARS * 1.5:
            cut = chunk.rfind(" ", 0, CHUNK_CHARS)
            cut = cut if cut > 0 else CHUNK_CHARS
            out.append(chunk[:cut])
            chunk = chunk[cut:]
        out.append(chunk)
    return out


def _ask(base_url: str, model: str, text: str) -> str:
    body = {
        "model": model,
        "stream": False,
        "think": False,
        "keep_alive": KEEP_LOADED,
        "options": {"temperature": 0},
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}],
    }
    try:
        reply = _request(f"{base_url}/api/chat", body, timeout=120)
    except urllib.error.HTTPError as exc:
        if exc.code != 400:
            raise
        body.pop("think")          # models without a thinking switch reject the field
        reply = _request(f"{base_url}/api/chat", body, timeout=120)
    content = reply.get("message", {}).get("content", "")
    return re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()


def punctuate(text: str, base_url: str, model: str) -> str:
    """Return text with punctuation restored; any chunk the model rewrote is kept as it was."""
    result = []
    for chunk in _chunks(text):
        try:
            fixed = _ask(base_url, model, chunk)
        except (OSError, ValueError) as exc:
            log.warning("smart punctuation: Ollama request failed (%s); using original text", exc)
            return text
        if fixed and _words(fixed) == _words(chunk):
            result.append(fixed)
        else:
            log.info("smart punctuation: model changed words in a chunk; kept the original")
            result.append(chunk)
    return "\n\n".join(r.strip() for r in result)


def pull_model(base_url: str, model: str = FALLBACK_MODEL, on_progress=lambda pct: None) -> None:
    """Download a model through Ollama, reporting progress as a percentage."""
    data = json.dumps({"model": model, "stream": True}).encode()
    req = urllib.request.Request(f"{base_url}/api/pull", data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3600) as resp:
        for line in resp:
            event = json.loads(line)
            if "error" in event:
                raise RuntimeError(event["error"])
            if event.get("total"):
                on_progress(int(100 * event.get("completed", 0) / event["total"]))
