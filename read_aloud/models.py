"""Download the Kokoro-82M model and the English female voices from Hugging Face.

Files come from one pinned revision and are checked against the SHA-256 checksums Hugging
Face publishes. A file that fails the check is deleted. Used by the app on first run and by
tools/download_models.py.
"""

from __future__ import annotations

import hashlib
import json
import urllib.request
from pathlib import Path
from typing import Callable

REPO = "onnx-community/Kokoro-82M-v1.0-ONNX"
REVISION = "1939ad2a8e416c0acfeecc08a694d14ef25f2231"
API_URL = f"https://huggingface.co/api/models/{REPO}/revision/{REVISION}?blobs=true"
FILE_URL = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{{path}}"
MODEL_FILE = "onnx/model.onnx"
VOICE_PREFIXES = ("voices/af_", "voices/bf_", "voices/hf_")   # English female voices


def is_installed(models: Path) -> bool:
    return (models / "kokoro-v1.0.onnx").exists() and any((models / "voices").glob("af_heart.bin"))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download(models: Path, on_progress: Callable[[int, str], None] = lambda pct, name: None) -> None:
    """Fetch every missing or damaged file, reporting overall progress (0-100)."""
    with urllib.request.urlopen(API_URL, timeout=30) as resp:
        info = json.load(resp)
    files = {s["rfilename"]: (s["lfs"]["sha256"], s["lfs"]["size"]) for s in info["siblings"] if s.get("lfs")}
    wanted = [MODEL_FILE] + sorted(p for p in files if p.startswith(VOICE_PREFIXES))
    total = sum(files[p][1] for p in wanted)
    done = 0
    for path in wanted:
        sha, size = files[path]
        dest = models / ("kokoro-v1.0.onnx" if path == MODEL_FILE else path)
        if dest.exists() and dest.stat().st_size == size and _sha256(dest) == sha:
            done += size
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(FILE_URL.format(path=path), timeout=60) as resp, tmp.open("wb") as out:
            while block := resp.read(1 << 20):
                out.write(block)
                done += len(block)
                on_progress(min(99, done * 100 // total), path)
        if _sha256(tmp) != sha:
            tmp.unlink()
            raise RuntimeError(f"Checksum mismatch for {path}; the download was discarded.")
        tmp.replace(dest)
    on_progress(100, "done")
