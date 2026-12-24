# Text-to-speech handoff: how Read Aloud speaks (for DocuVoice)

This document describes every text-to-speech detail in **Read Aloud**, an offline Windows app that reads selected text aloud. It was written so that another app, **DocuVoice**, can use the same voice and the same rules.
You don't need to have seen Read Aloud to use it. All values come from Read Aloud's source code as of 2026-12-20:
`read_aloud/text_prep.py`, `read_aloud/engine.py`, `read_aloud/reader.py`, `tools/download_models.py` and `tools/make_voice_samples.py`.

**In one paragraph:** Read Aloud uses the open **Kokoro-82M** voice model in ONNX format. It runs locally through **ONNX Runtime**, using the **kokoro-onnx** Python library, with **espeak-ng** turning words into sounds (phonemes). The default voice is **af_heart** (American female). Before speaking, plain rules (no AI) clean the text and split it into sentences. Each sentence gets its own pause length, so the reading sounds human instead of robotic. Speech is made a few sentences ahead while the current one plays. The first sentence starts in about 0.4 s, and on a CPU the voice runs about 7× faster than real time.

---

## 1. Model and source

| Item | Value |
|---|---|
| Model | Kokoro-82M v1.0 (original by `hexgrad/Kokoro-82M`) |
| ONNX build used | Hugging Face repo **`onnx-community/Kokoro-82M-v1.0-ONNX`** |
| Pinned revision (commit) | **`1939ad2a8e416c0acfeecc08a694d14ef25f2231`** |
| License | **Apache-2.0** (Hugging Face model card; allows free and commercial redistribution) |
| File list and checksums API | `https://huggingface.co/api/models/onnx-community/Kokoro-82M-v1.0-ONNX/revision/<rev>?blobs=true` (each file's `lfs.sha256`) |
| Download URL pattern | `https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX/resolve/<rev>/<path>` |

### Files Read Aloud uses

| Repo path | Saved locally as | Size (bytes) | SHA-256 |
|---|---|---|---|
| `onnx/model.onnx` (full precision, fp32) | `models/kokoro-v1.0.onnx` | 325,532,232 | `8fbea51ea711f2af382e88c833d9e288c6dc82ce5e98421ea61c058ce21a34cb` |
| `voices/af_heart.bin` (default voice) | `models/voices/af_heart.bin` | 522,240 | `d583ccff3cdca2f7fae535cb998ac07e9fcb90f09737b9a41fa2734ec44a8f0b` |

Read Aloud also downloads the other English female voices, each 522,240 bytes:
- American: `af_alloy`, `af_aoede`, `af_bella`, `af_jessica`, `af_kore`, `af_nicole`, `af_nova`, `af_river`, `af_sarah`, `af_sky`
- British: `bf_alice`, `bf_emma`, `bf_isabella`, `bf_lily`
- Hindi: `hf_alpha`, `hf_beta`

Each one's checksum comes from the API above. The model plus 17 voices come to about 334 MB.

**How the download works** (`tools/download_models.py`):
1. Read the file list for the pinned revision from the API, with each file's `lfs.sha256`.
2. Stream each file to `<name>.part`.
3. Compute its SHA-256. On a mismatch, delete the `.part` file and stop with an error. On a match, rename it to the final name.
4. Skip files that already exist with the right checksum.

Pinning the revision means the same bytes are fetched every time.

**Smaller model variants in the same repo** (Read Aloud didn't test these):

| File | Size |
|---|---|
| `onnx/model_fp16.onnx` | 163 MB |
| `onnx/model_quantized.onnx` | 92 MB |
| `onnx/model_q8f16.onnx` | 86 MB |

They could shrink a download if quality holds up.

### License note: espeak-ng is GPL-3.0
kokoro-onnx turns text into phonemes with **espeak-ng**, through the **phonemizer** library. Both are **GPL-3.0**. If an app ships espeak-ng, the GPL affects how that app may be licensed and distributed. The two usual choices are:
- license the whole app as GPL-3.0, or
- ship espeak-ng as a separate, replaceable component with its source and license notice.

The Kokoro weights themselves are Apache-2.0. DocuVoice's Piper runtime probably carries espeak-ng already; check `docs/LICENSE_COMPLIANCE.md` there.

---

## 2. Runtime and libraries

Python 3.12.10, Windows 11 x64. Versions installed in Read Aloud's `.venv`:

| Package | Version | Role |
|---|---|---|
| `kokoro-onnx` | **0.6.1** | Kokoro wrapper: text → phonemes → tokens → ONNX inference |
| `onnxruntime` | **1.32.0** | Runs the model (CPU build; the pip wheel lists only `CPUExecutionProvider` and `AzureExecutionProvider`) |
| `phonemizer` | 3.6.0 | Phonemizer front end (GPL-3.0) |
| `espeakng-loader` | 0.2.4 | Ships `espeak-ng.dll` and `espeak-ng-data`; the log reports backend **espeak 1.52.0** |
| `numpy` | 2.5.5 | Audio arrays |
| `soundfile` | 0.14.0 (libsndfile 1.2.2) | Writing WAV/OGG files |
| `sounddevice` | 0.5.6 | Speaker playback (PortAudio) |

Install line:

```powershell
python -m pip install kokoro-onnx==0.6.1 onnxruntime==1.32.0 numpy soundfile sounddevice
```

(`phonemizer` and `espeakng-loader` are installed automatically as dependencies of `kokoro-onnx`.)

**GPU (not tested yet):** Read Aloud asks for these execution providers in order: `CUDAExecutionProvider`, `DmlExecutionProvider`, `CPUExecutionProvider`. It uses whichever is installed.
- CUDA needs the `onnxruntime-gpu` package instead of `onnxruntime`.
- DirectML (AMD, Intel and NVIDIA GPUs on Windows) needs `onnxruntime-directml`.

With only `onnxruntime`, the CPU is used, and it is already fast enough (section 5).

---

## 3. Voice

| Setting | Value |
|---|---|
| Default voice | **`af_heart`**: Kokoro's top-rated voice, chosen by the user after comparing 17 sample clips |
| Output format | **24,000 Hz, mono, float32** in the range −1..1 (`SAMPLE_RATE = 24000`) |
| Language code | **`en-us`**; **`en-gb`** for voices starting with `b` (`bf_*`, `bm_*`). Rule: `"en-gb" if voice.startswith("b") else "en-us"` |
| Speed | `kokoro.create(..., speed=s)`. The UI allows **0.6 to 1.6** in steps of **0.1**, default **1.0** |
| Call | `audio, rate = kokoro.create(text, voice=voice, speed=speed, lang=lang)`. `rate` is always 24000 |

### Packing the voice files for kokoro-onnx
The Hugging Face voice files are **raw float32 arrays with no header**: 522,240 bytes = 130,560 floats = **510 × 1 × 256**. kokoro-onnx instead expects one NumPy **`.npz`** file holding all voices, keyed by name. Read Aloud builds it once, and rebuilds it if any `.bin` file is newer than the pack:

```python
styles = {b.stem: np.fromfile(b, dtype=np.float32).reshape(-1, 1, 256)
          for b in sorted(Path("models/voices").glob("*.bin"))}
np.savez("models/voices-en.npz", **styles)
```

Then load the model with your own ONNX session, so you control the providers:

```python
session = ort.InferenceSession("models/kokoro-v1.0.onnx", providers=providers)
kokoro = Kokoro.from_session(session, "models/voices-en.npz")
```

kokoro-onnx 0.6.1 handles both names this model's input can have: `tokens` in older exports, `input_ids` in this one.

### Voice blending and mood presets (planned, not built in Read Aloud yet)
A voice is a style array, and `create()` also accepts a NumPy array as `voice`. Two voices can therefore be blended:

```python
style = 0.7 * kokoro.get_voice_style("af_heart") + 0.3 * kokoro.get_voice_style("bf_emma")
audio, _ = kokoro.create(text, voice=style, speed=0.9, lang="en-us")
```

Planned mood presets, from measuring each clip's pitch, pace and loudness:

| Mood | Preset |
|---|---|
| Default (confident) | `af_heart`, speed 1.0 |
| Calm | `af_heart` + `bf_emma`, slightly slower |
| Soothing | `af_heart` + `af_nova`, slower |
| Energetic | `af_sarah`, slightly faster |

**Listening notes on the voices:**
- `bf_emma` has the most even pitch.
- `af_nova` is the softest.
- `af_nicole` is a slow, whisper-like style, about 50% longer than the others. It's good for relaxing, too slow for documents.
- `af_jessica`, `af_river`, `bf_alice` and `bf_lily` are rated lowest by Kokoro's author.
- The Hindi voices (`hf_*`) give an Indian accent but mispronounce some English words.

---

## 4. Text preparation rules (`read_aloud/text_prep.py`)

The voice reads exactly what it gets, so natural pauses depend on clean, punctuated input. `prepare(raw)` returns a list of `Segment(text, pause, kind, paragraph)`. Each segment is one call to `kokoro.create()`, followed by `pause` seconds of silence. The full source is in **Appendix A**: copy it as-is.

### 4.1 Pause values (seconds)

| Constant | Value | When |
|---|---|---|
| `PAUSE_CLAUSE` | **0.18** | After the first parts of a long sentence split at `;` or `:` |
| `PAUSE_SENTENCE` | **0.30** | After a normal sentence |
| `PAUSE_QUESTION` | **0.38** | After a sentence ending in `?` or `!` |
| `PAUSE_BULLET` | **0.45** | After a bullet item |
| `PAUSE_PARAGRAPH` | **0.75** | After the last segment of a paragraph |
| `PAUSE_HEADING` | **0.90** | After a heading |

When rules overlap, the **longer** pause wins. For example, a question that ends a paragraph gets max(0.38, 0.75) = 0.75 s.

### 4.2 Normalization
1. `\r\n` and `\r` become `\n`.
2. Soft hyphens (U+00AD) are removed.
3. Zero-width characters (U+200B, U+200C, U+200D, U+FEFF) are removed.
4. Non-breaking spaces (U+00A0) and tabs become spaces.
5. Runs of spaces, form feeds and vertical tabs collapse to one space.
6. Each line is trimmed.

### 4.3 Paragraphs and line joining (PDF fix)
- **Paragraphs** are separated by one or more blank lines (`\n\s*\n+`). Empty lines inside a block are dropped.
- Within a paragraph, lines are **joined with a space**. This fixes PDF text where every visual line ends with a newline.
- **Hyphenated line breaks:** if the text so far ends in `letter + "-"` and the next line starts lowercase, the hyphen is removed and the two are joined with no space. So `re-` + `quest` becomes `request`.

### 4.4 Bullets
A line matching this pattern starts a new **bullet** unit, and the marker is removed:

```
^\s*(?:[•●○◦▪▫■□‣⁃∙·\-\*–—]|\(?\d{1,3}[.)]|\(?[a-zA-Z][.)])\s+
```

That covers bullet symbols, dashes, `*`, `1.`, `1)`, `(1)`, `a.`, `a)` and `(a)`, each followed by whitespace. A bullet gets a full stop if it has no closing punctuation, and its pause is at least 0.45 s.

### 4.5 Heading detection
The **first line** of a unit is a heading when all of these are true:
- The paragraph block has **more than one line**.
- The line has **1 to 8 words**.
- It doesn't end with sentence punctuation (`. ! ? … : ;`, ignoring trailing quotes and brackets).
- It doesn't end with `,` or `-`.
- The **next line starts with an uppercase letter**.

A heading is spoken on its own with a full stop added, followed by 0.90 s of silence.

### 4.6 Closing punctuation
Any unit that doesn't end in `. ! ? … : ;` gets a `.` added, after removing a trailing comma. This gives the voice a falling, finished tone.
"Closers" ignored at the end of a check: `" ' ” ’ ) ] »`.

### 4.7 Speakable rewrites (`speakable()`), applied in order
1. **URLs:** `https?://(www.)?host/...` becomes just the host. For example, `https://www.example.com/docs?id=3` becomes `example.com`.
2. **Abbreviation expansions**, matched only when not preceded by a letter, digit or dot:

   | Abbreviation | Spoken as |
   |---|---|
   | `e.g.` | for example |
   | `i.e.` | that is |
   | `etc.` | et cetera |
   | `vs.` | versus |
   | `approx.` | approximately |
   | `Dr.` | Doctor |
   | `Mr.` | Mister |
   | `Mrs.` | Missus |
   | `Prof.` | Professor |
   | `Fig.` | Figure |
   | `fig.` | figure |

3. **Symbols:** `&` becomes " and ", `→` becomes " to ", `←` becomes " from ".
4. **Separators:** a `|` or `•` with any spaces around it becomes `, ` (a short pause).
5. Three or more dots become `…`.
6. Repeated spaces collapse to one, and the result is trimmed.

A unit left with no letters or digits (for example a lone `•`) is skipped.

### 4.8 Sentence splitting
- **Split point:** `[.!?…]+`, then any closing quotes or brackets, then whitespace, then (lookahead) an optional opening quote or bracket and an **uppercase letter or digit**.
- **Not split** when the match starts with `.` and the word before it (lowercased, without its dot) is in the no-split list, or is a **single letter** (initials such as "J. K. Rowling").
- **No-split list** (`NO_SPLIT_AFTER`):
  `mr mrs ms dr prof sr jr st vs etc eg ie no fig vol inc ltd co corp dept est approx jan feb mar apr jun jul aug sep sept oct nov dec u.s e.g i.e`
- A lowercase word after a dot never starts a new sentence (for example `5 p.m. on Friday`).

### 4.9 Long sentences
If a sentence is **longer than 300 characters** (`LONG_SENTENCE = 300`), it is split after `;` or `:` followed by whitespace. Every piece except the last gets `PAUSE_CLAUSE` (0.18 s). If there is no `;` or `:`, the sentence is spoken whole; kokoro-onnx splits long phoneme sequences internally. Shorter pieces mean the first audio arrives sooner.

### 4.10 Worked example
Input:
```
Chapter One
The attacker sends a crafted re-
quest to the server, which then
forwards it to the internal API. Dr. Smith noticed it at 9 p.m.

Why did nobody else notice? Nobody was watching the logs.
• Check the logs daily
• Rotate the keys
```
Output (7 segments):

| # | Text | Pause (s) |
|---|---|---|
| 0 | Chapter One. | 0.90 |
| 1 | The attacker sends a crafted request to the server, which then forwards it to the internal API. | 0.30 |
| 2 | Doctor Smith noticed it at 9 p.m. | 0.75 |
| 3 | Why did nobody else notice? | 0.38 |
| 4 | Nobody was watching the logs. | 0.30 |
| 5 | Check the logs daily. | 0.45 |
| 6 | Rotate the keys. | 0.75 |

Read Aloud's tests (`tests/test_text_prep.py`, 11 tests) cover:
- joining broken PDF lines
- abbreviations
- initials
- headings
- bullets
- paragraph and question pauses
- URLs and symbols
- `e.g.`
- the missing final full stop
- empty input

---

## 5. Playback design (`read_aloud/engine.py`, `read_aloud/reader.py`)

### 5.1 Trimming silence
Kokoro adds its own silence before and after each clip. Read Aloud cuts it away so that only the pause table decides the rhythm:
- Find the first and last sample where `|sample| > 0.01`.
- Keep **30 ms** of margin on each side.
- If nothing is above the threshold, return an empty clip.

### 5.2 Two threads with a lookahead queue
- **Maker thread:** for each segment, calls `synth()` and puts `(index, segment, audio)` on a `queue.Queue(maxsize=3)` (`LOOKAHEAD = 3`), then puts an end marker after the last one. Because the queue is small, **speed changes take effect within 3 sentences**, since the speed is read when each sentence is made. It also uses little memory on long documents.
- **Player thread:** opens one `sounddevice.OutputStream(samplerate=24000, channels=1, dtype="float32")` per reading. For each item it reports "now reading sentence *i* of *n*" (for highlighting), writes the clip, then writes `pause` seconds of zeros.
- **One model lock:** calls into the model are serialized with a `threading.Lock`.

### 5.3 Pause, skip and stop
Audio is written in **50 ms blocks** (`BLOCK = 24000 // 20 = 1200` samples), and the controls are checked between blocks:
- **Pause:** a flag. The player sleeps 50 ms at a time until it is cleared.
- **Skip:** a flag. The rest of the current clip and its pause are dropped. The flag is cleared when the next sentence starts.
- **Stop:** every reading has a session number. Stop or a new reading increases it, and both threads quit at their next check. `stop()` waits up to 2 s for them.

All three react within about 50 ms.

States: `idle`, `reading`, `paused`. Errors in either thread are reported through a callback instead of hanging.

### 5.4 Warm-up
On startup, after loading the model, Read Aloud speaks `"Ready."` once without playing it. This takes the one-time slowness of the first inference away from the user's first real reading.

### 5.5 Measured performance
Measured on an Intel i9-14900KF (24 cores), 64 GB RAM, CPU only (`CPUExecutionProvider`):

| Measure | Result |
|---|---|
| First sentence ready (model already loaded) | **0.38 s** |
| Speed | About **7× faster than real time** (a 22.5 s clip took 3.0 s; all 17 voice samples took 2.7–4.8 s for 19.8–34.4 s of audio) |
| Memory | About **480 MB** working set with the model loaded |
| Model load | About 1–2 s |

---

## 6. Lessons learned

1. **libsndfile crashes on one large Ogg Vorbis write.** `sf.write(path, audio, 24000, format="OGG", subtype="VORBIS")` on a 22 s clip killed the process with exit code 253 and left a 3 KB file. A 5 s write worked. Writing in blocks fixes it:
   ```python
   with sf.SoundFile(path, "w", 24000, 1, format="OGG", subtype="VORBIS") as f:
       for i in range(0, len(audio), 8192):
           f.write(audio[i:i + 8192])
   ```
   This happened with soundfile 0.14.0 / libsndfile 1.2.2. WAV writes were never affected.
2. **The phonemizer warns `words count mismatch on 100.0% of the lines (1/1)` for every sentence.** The warning is harmless and the audio is correct. Silence it with `logging.getLogger("phonemizer").setLevel(logging.ERROR)`.
3. **Detecting text selection by the I-beam cursor fails.** Read Aloud first showed its floating button only when the pointer at mouse-down was the standard I-beam (`LoadCursor(NULL, IDC_IBEAM)` compared with `GetCursorInfo().hCursor`). That never matched in **Chrome** (window class `Chrome_WidgetWin_1`) or **Foxit** (`classFoxitReader`), because they and custom pointer schemes use their own cursor handles. Read Aloud now treats either of these as a selection:
   - a drag of more than 10 px lasting more than 120 ms, inside a window that didn't move, or
   - a double-click.

   It still excludes the desktop, taskbar, File Explorer and its own windows. This is a UI lesson, not a voice lesson, but it matters for any "read the selected text" feature.
4. **The Hugging Face voice files are not `.npz`.** They are headerless float32 arrays and must be reshaped to `(-1, 1, 256)` and packed (section 3).
5. **The first inference is slower.** Warm up once at startup (section 5.4).
6. **Pages with separate audio files may not load in embedded previews.** For a page with sample players, embed the audio as `data:audio/ogg;base64,...` (about 140 KB per 22 s clip) so the page works on its own.

---

## 7. Minimal working example

Save Appendix A as `text_prep.py` and this file as `kokoro_speak.py` in the same folder. Put the model in `models/kokoro-v1.0.onnx` and at least `models/voices/af_heart.bin` (section 1).

```python
"""kokoro_speak.py - read a paragraph aloud's voice and rules.

Usage:  python kokoro_speak.py [models_dir] [out.wav]
Needs:  pip install kokoro-onnx==0.6.1 onnxruntime==1.32.0 numpy soundfile sounddevice
"""
import logging
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
import soundfile as sf
from kokoro_onnx import Kokoro

from text_prep import prepare   # Appendix A

logging.getLogger("phonemizer").setLevel(logging.ERROR)   # harmless per-sentence warning
SR = 24000
MODELS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("models")
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("kokoro_speak.wav")
VOICE, SPEED = "af_heart", 1.0


def voice_pack(models: Path) -> Path:
    """Pack Hugging Face's raw voice files (510x1x256 float32) into the .npz kokoro-onnx reads."""
    pack = models / "voices-en.npz"
    if not pack.exists():
        np.savez(pack, **{b.stem: np.fromfile(b, dtype=np.float32).reshape(-1, 1, 256)
                          for b in sorted((models / "voices").glob("*.bin"))})
    return pack


def trim(audio: np.ndarray, threshold: float = 0.01, margin: int = int(SR * 0.03)) -> np.ndarray:
    loud = np.flatnonzero(np.abs(audio) > threshold)
    return audio[:0] if loud.size == 0 else audio[max(0, loud[0] - margin): loud[-1] + margin]


wanted = ("CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider")
providers = [p for p in wanted if p in ort.get_available_providers()]
session = ort.InferenceSession(str(MODELS / "kokoro-v1.0.onnx"), providers=providers)
kokoro = Kokoro.from_session(session, str(voice_pack(MODELS)))
lang = "en-gb" if VOICE.startswith("b") else "en-us"

text = """Getting Started
Select any text, e.g. a paragraph from a PDF, and Read Aloud speaks it. It pauses
at commas, stops at full stops, and takes a breath between paragraphs.

Does it sound natural? Try it with your own documents!"""

parts = []
for seg in prepare(text):
    audio, rate = kokoro.create(seg.text, voice=VOICE, speed=SPEED, lang=lang)
    parts.append(trim(audio.astype(np.float32)))
    parts.append(np.zeros(int(SR * seg.pause), dtype=np.float32))
    print(f"{seg.kind:9s} pause {seg.pause:.2f}s  {seg.text}")

speech = np.concatenate(parts)
sf.write(OUT, speech, SR)                      # 24 kHz mono WAV
print(f"Wrote {OUT} ({len(speech) / SR:.1f} s) using {session.get_providers()[0]}")

if "--play" in sys.argv:
    import sounddevice as sd
    sd.play(speech, SR)
    sd.wait()
```

This example makes the whole text first and then saves or plays it. For long documents, use the two-thread design in section 5 so speech starts after the first sentence.

---

## 8. Checklist for integrating into DocuVoice

DocuVoice (Tauri/Rust + React) already runs **Piper** through a private Python runtime (`<voices>\runtime\Scripts\python.exe`). Its Rust code launches an inline script with `-I` and reads back WAV bytes (`piper_speech` in `src-tauri/src/lib.rs`). Kokoro fits the same pattern:

1. **Runtime:** install `kokoro-onnx==0.6.1` and `onnxruntime==1.32.0` into the same private runtime, or a separate one.
2. **Download:** fetch `onnx/model.onnx` and the chosen `voices/*.bin` from the **pinned revision**, and **check each SHA-256** before use (section 1). Store them in DocuVoice's voices folder, not in the app folder.
3. **Voice pack:** build the `.npz` once after download (section 3).
4. **Keep the model loaded.** Loading takes about 1–2 s, so starting a new process per sentence (as the Piper path does) would add that to every call. Run **one long-lived worker process** instead: it loads Kokoro once, warms up with `"Ready."`, then reads one request per line on stdin (for example JSON `{text, voice, speed}`) and returns WAV bytes or raw 24 kHz float32. Keep DocuVoice's existing limits (90 s timeout, 20 MB output cap).
5. **Text rules:** run `prepare()` (Appendix A) **before** synthesis. DocuVoice already has text-repair code (`src/lib/wordRepair.ts`); run that first, then these rules. Send **one segment per request**, and insert each segment's `pause` as silence, either in the worker or in the player.
6. **Language:** `en-us`, or `en-gb` for `b*` voices. Default voice `af_heart`, speed 1.0, range 0.6–1.6.
7. **Trim** each clip (threshold 0.01, 30 ms margin) before adding the pause.
8. **Streaming:** keep about 3 sentences made ahead of the one playing. Report "now reading *i* of *n*" so the reader can highlight the current sentence.
9. **Logging:** set the `phonemizer` logger to ERROR. Never log the document text.
10. **Licensing:** add Kokoro (Apache-2.0), kokoro-onnx, phonemizer (GPL-3.0) and espeak-ng (GPL-3.0) to `THIRD_PARTY_NOTICES.md`, and review the GPL point in section 1.
11. **Test** with the worked example in section 4.10. Check that you get 7 segments with the pauses shown, and that the first audio arrives in under 1 s on CPU.

---

## Appendix A: `text_prep.py` (complete, copy as-is)

```python
"""Turn raw selected text into speakable segments with natural pauses.

Copied text is often messy: PDF lines broken mid-sentence, bullets, headings with no full stop,
abbreviations that look like sentence ends. This module fixes the layout with plain rules
(no AI) and splits the text into sentences, each with the pause that should follow it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Pauses (seconds) added after each kind of segment.
PAUSE_CLAUSE = 0.18      # long sentence split at ; or :
PAUSE_SENTENCE = 0.30
PAUSE_QUESTION = 0.38    # after ? and !
PAUSE_BULLET = 0.45
PAUSE_PARAGRAPH = 0.75
PAUSE_HEADING = 0.90

# Abbreviations expanded before speaking (unambiguous ones only).
EXPANSIONS = {
    "e.g.": "for example",
    "i.e.": "that is",
    "etc.": "et cetera",
    "vs.": "versus",
    "approx.": "approximately",
    "Dr.": "Doctor",
    "Mr.": "Mister",
    "Mrs.": "Missus",
    "Prof.": "Professor",
    "Fig.": "Figure",
    "fig.": "figure",
}

# Abbreviations that end with a dot but do not end a sentence.
NO_SPLIT_AFTER = {
    "mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc", "eg", "ie", "no",
    "fig", "vol", "inc", "ltd", "co", "corp", "dept", "est", "approx", "jan", "feb",
    "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "u.s", "e.g", "i.e",
}

BULLET_RE = re.compile(r"^\s*(?:[•●○◦▪▫■□‣⁃∙·\-\*–—]|\(?\d{1,3}[.)]|\(?[a-zA-Z][.)])\s+")
URL_RE = re.compile(r"\bhttps?://(?:www\.)?([^\s/]+)[^\s]*", re.IGNORECASE)
TERMINAL = ".!?…"
CLOSERS = "\"'”’)]»"
LONG_SENTENCE = 300


@dataclass(frozen=True)
class Segment:
    text: str
    pause: float          # seconds of silence after this segment
    kind: str             # "sentence", "clause", "bullet", "heading"
    paragraph: int


def normalize(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00ad", "")                       # soft hyphen
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)   # zero-width characters
    text = text.replace("\u00a0", " ").replace("\t", " ")
    text = re.sub(r"[ \f\v]+", " ", text)
    return "\n".join(line.strip() for line in text.split("\n"))


def _ends_sentence(line: str) -> bool:
    return line.rstrip(CLOSERS)[-1:] in TERMINAL + ":;"


def _is_heading(line: str, next_line: str | None) -> bool:
    """A short line with no closing punctuation, followed by text that starts a new sentence."""
    words = line.split()
    return (
        next_line is not None
        and 0 < len(words) <= 8
        and not _ends_sentence(line)
        and not line.endswith((",", "-"))
        and next_line[:1].isupper()
    )


def _units(block: list[str]) -> list[tuple[str, str]]:
    """Merge the lines of one paragraph block into (kind, text) units."""
    units: list[tuple[str, str]] = []
    current = ""
    kind = "sentence"

    def flush() -> None:
        nonlocal current
        if current:
            units.append((kind, current))
        current = ""

    for i, line in enumerate(block):
        next_line = block[i + 1] if i + 1 < len(block) else None
        bullet = BULLET_RE.match(line)
        if bullet:
            flush()
            kind, current = "bullet", line[bullet.end():].strip()
            continue
        if not current:
            if _is_heading(line, next_line) and len(block) > 1:
                units.append(("heading", line))
                continue
            kind, current = "sentence", line
            continue
        if re.search(r"[A-Za-z]-$", current) and line[:1].islower():
            current = current[:-1] + line          # re-\nquest  ->  request
        else:
            current = f"{current} {line}"
    flush()
    return units


def speakable(text: str) -> str:
    """Rewrite symbols and abbreviations the voice would read badly."""
    text = URL_RE.sub(lambda m: m.group(1), text)
    for short, long in EXPANSIONS.items():
        text = re.sub(rf"(?<![\w.]){re.escape(short)}", long, text)
    text = text.replace("&", " and ").replace("→", " to ").replace("←", " from ")
    text = re.sub(r"\s*[|•]\s*", ", ", text)
    text = re.sub(r"\.{3,}", "…", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def _split_sentences(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    for m in re.finditer(r"[.!?…]+[\"'”’)\]»]*\s+(?=[\"'“‘(\[]?[A-Z0-9])", text):
        before = text[start:m.start()].split()
        last = before[-1].lower().rstrip(".") if before else ""
        if m.group().startswith(".") and (last in NO_SPLIT_AFTER or re.fullmatch(r"[a-z]", last)):
            continue                                 # "Dr. Smith", "J. K. Rowling"
        parts.append(text[start:m.end()].strip())
        start = m.end()
    tail = text[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def _split_long(sentence: str) -> list[str]:
    if len(sentence) <= LONG_SENTENCE:
        return [sentence]
    pieces = [p.strip() for p in re.split(r"(?<=[;:])\s+", sentence) if p.strip()]
    return pieces if len(pieces) > 1 else [sentence]


def _close(text: str) -> str:
    return text if _ends_sentence(text) else text.rstrip(",") + "."


def prepare(raw: str) -> list[Segment]:
    """Clean raw text and split it into segments ready to be spoken."""
    text = normalize(raw)
    blocks = [b.split("\n") for b in re.split(r"\n\s*\n+", text) if b.strip()]
    segments: list[Segment] = []
    for p_index, block in enumerate(blocks):
        block = [line for line in block if line]
        for kind, unit in _units(block):
            unit = speakable(unit)
            if not re.search(r"\w", unit):
                continue
            if kind == "heading":
                segments.append(Segment(_close(unit), PAUSE_HEADING, "heading", p_index))
                continue
            for sentence in _split_sentences(_close(unit)):
                pieces = _split_long(sentence)
                for j, piece in enumerate(pieces):
                    last = j == len(pieces) - 1
                    if not last:
                        pause, seg_kind = PAUSE_CLAUSE, "clause"
                    elif piece.rstrip(CLOSERS)[-1:] in "?!":
                        pause, seg_kind = PAUSE_QUESTION, "sentence"
                    else:
                        pause, seg_kind = PAUSE_SENTENCE, "sentence"
                    segments.append(Segment(piece, pause, seg_kind, p_index))
            if kind == "bullet" and segments:
                last_seg = segments[-1]
                segments[-1] = Segment(last_seg.text, max(last_seg.pause, PAUSE_BULLET), last_seg.kind, p_index)
        if segments and segments[-1].paragraph == p_index:
            last_seg = segments[-1]
            segments[-1] = Segment(last_seg.text, max(last_seg.pause, PAUSE_PARAGRAPH), last_seg.kind, p_index)
    return segments
```
