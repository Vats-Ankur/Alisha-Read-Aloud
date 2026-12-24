"""Make one sample clip per downloaded voice, plus a page to listen and compare.

Run from the project root after tools\\download_models.py:

    .venv\\Scripts\\python.exe tools\\make_voice_samples.py
"""

from __future__ import annotations

import base64
import html
import time
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
VOICE_DIR = MODELS_DIR / "voices"
VOICES_NPZ = MODELS_DIR / "voices-en-female.npz"
OUT_DIR = ROOT / "samples"

SAMPLE_TEXT = """Hello, this is Read Aloud. Select any text, right-click, and I'll read it aloud for you.

I pause at commas, stop at full stops, and take a short breath between paragraphs. Did you notice how my voice rises when I ask a question?

This clip was made on the 20th of December, 2026, entirely on your own computer, with no internet connection."""

PARAGRAPH_PAUSE_S = 0.75

ACCENTS = {
    "af": ("American", "en-us"),
    "bf": ("British", "en-gb"),
    "hf": ("Hindi voice speaking English", "en-us"),
}


def build_voice_pack() -> None:
    """Pack the per-voice .bin files from Hugging Face into one .npz file for kokoro-onnx."""
    styles = {
        path.stem: np.fromfile(path, dtype=np.float32).reshape(-1, 1, 256)
        for path in sorted(VOICE_DIR.glob("*.bin"))
    }
    np.savez(VOICES_NPZ, **styles)


def speak(kokoro: Kokoro, voice: str, lang: str) -> tuple[np.ndarray, int]:
    parts, rate = [], 24000
    for i, paragraph in enumerate(p.strip() for p in SAMPLE_TEXT.split("\n\n")):
        audio, rate = kokoro.create(paragraph, voice=voice, speed=1.0, lang=lang)
        if i:
            parts.append(np.zeros(int(rate * PARAGRAPH_PAUSE_S), dtype=np.float32))
        parts.append(audio.astype(np.float32))
    return np.concatenate(parts), rate


def audio_data_uri(voice: str) -> str:
    """Embed the clip in the page itself, so the page works on its own wherever it is opened."""
    data = base64.b64encode((OUT_DIR / f"{voice}.ogg").read_bytes()).decode("ascii")
    return f"data:audio/ogg;base64,{data}"


def write_page(rows: list[tuple[str, str, float, float]]) -> None:
    cards = []
    for voice, accent, seconds, rtf in rows:
        cards.append(
            f'<div class="card"><h2>{html.escape(voice)}</h2>'
            f'<p>{html.escape(accent)} &middot; {seconds:.1f} s clip &middot; made in {rtf:.2f}&times; real time</p>'
            f'<audio controls preload="none" src="{audio_data_uri(voice)}"></audio></div>'
        )
    text_html = "".join(f"<p>{html.escape(p)}</p>" for p in SAMPLE_TEXT.split("\n\n"))
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Read Aloud voice samples</title>
<style>
body{{font-family:Segoe UI,system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;color:#1d1d1f;background:#fafafa}}
h1{{margin-bottom:.2rem}} .lead{{color:#555}}
blockquote{{background:#fff;border-left:4px solid #7c5cff;margin:1rem 0;padding:.5rem 1rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:1rem}}
.card{{background:#fff;border:1px solid #e3e3e8;border-radius:10px;padding:.8rem 1rem}}
.card h2{{font-size:1.05rem;margin:.2rem 0}} .card p{{font-size:.85rem;color:#666;margin:.2rem 0 .6rem}}
audio{{width:100%}}
</style></head><body>
<h1>Read Aloud voice samples</h1>
<p class="lead">Every voice reads the same text. Pick the one you want as Read Aloud's default.</p>
<blockquote>{text_html}</blockquote>
<div class="grid">{''.join(cards)}</div>
</body></html>"""
    (OUT_DIR / "index.html").write_text(page, encoding="utf-8")


def main() -> None:
    build_voice_pack()
    kokoro = Kokoro(str(MODELS_DIR / "kokoro-v1.0.onnx"), str(VOICES_NPZ))
    OUT_DIR.mkdir(exist_ok=True)
    rows = []
    for voice in sorted(p.stem for p in VOICE_DIR.glob("*.bin")):
        accent, lang = ACCENTS[voice[:2]]
        start = time.perf_counter()
        audio, rate = speak(kokoro, voice, lang)
        took = time.perf_counter() - start
        seconds = len(audio) / rate
        sf.write(OUT_DIR / f"{voice}.wav", audio, rate)
        # libsndfile crashes on one large Vorbis write, so write the clip in blocks.
        with sf.SoundFile(OUT_DIR / f"{voice}.ogg", "w", rate, 1, format="OGG", subtype="VORBIS") as ogg:
            for start_at in range(0, len(audio), 8192):
                ogg.write(audio[start_at:start_at + 8192])
        rows.append((voice, accent, seconds, took / seconds))
        print(f"{voice:12s} {accent:30s} {seconds:5.1f} s audio in {took:4.1f} s")
    write_page(rows)
    print(f"Listening page: {OUT_DIR / 'index.html'}")


if __name__ == "__main__":
    main()
