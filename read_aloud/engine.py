"""Kokoro speech engine: loads the model once and turns one sentence into audio."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import numpy as np
import onnxruntime as ort
from kokoro_onnx import Kokoro

log = logging.getLogger("read_aloud")
SAMPLE_RATE = 24000
# CUDA is used when the onnxruntime-gpu package is installed. DirectML is left out on purpose:
# it cannot run Kokoro's ConvTranspose layers (tested with onnxruntime-directml 1.24.4).
PREFERRED_PROVIDERS = ("CUDAExecutionProvider", "CPUExecutionProvider")


def build_voice_pack(models: Path) -> Path:
    """Pack the per-voice .bin files from Hugging Face into the single .npz kokoro-onnx reads."""
    pack = models / "voices-en.npz"
    bins = sorted((models / "voices").glob("*.bin"))
    if not bins:
        raise FileNotFoundError(f"No voices found in {models / 'voices'}")
    if not pack.exists() or pack.stat().st_mtime < max(b.stat().st_mtime for b in bins):
        styles = {b.stem: np.fromfile(b, dtype=np.float32).reshape(-1, 1, 256) for b in bins}
        np.savez(pack, **styles)
    return pack


def _trim(audio: np.ndarray, threshold: float = 0.01, margin_s: float = 0.03) -> np.ndarray:
    """Cut leading and trailing silence so our own pauses decide the rhythm."""
    loud = np.flatnonzero(np.abs(audio) > threshold)
    if loud.size == 0:
        return audio[:0]
    margin = int(SAMPLE_RATE * margin_s)
    return audio[max(0, loud[0] - margin): loud[-1] + margin]


class Engine:
    def __init__(self, models: Path):
        model_file = models / "kokoro-v1.0.onnx"
        if not model_file.exists():
            raise FileNotFoundError(f"Kokoro model not found: {model_file}. Run tools\\download_models.py")
        self._lock = threading.Lock()
        pack = str(build_voice_pack(models))
        available = ort.get_available_providers()
        providers = [p for p in PREFERRED_PROVIDERS if p in available]
        # Try the GPU first, but some GPU back-ends cannot run every layer of Kokoro
        # (DirectML fails on ConvTranspose): test it, and fall back to the CPU if it fails.
        while True:
            session = ort.InferenceSession(str(model_file), providers=providers)
            self._kokoro = Kokoro.from_session(session, pack)
            self.provider = session.get_providers()[0]
            if self.provider == "CPUExecutionProvider":
                break
            try:
                self._kokoro.create("Test.", voice="af_heart", lang="en-us")
                break
            except Exception as exc:
                log.warning("engine: %s failed (%s); using the CPU instead", self.provider, exc)
                providers = ["CPUExecutionProvider"]

    @property
    def voices(self) -> list[str]:
        return sorted(self._kokoro.get_voices())

    def synth(self, text: str, voice: str, speed: float) -> np.ndarray:
        lang = "en-gb" if voice.startswith("b") else "en-us"
        with self._lock:
            audio, rate = self._kokoro.create(text, voice=voice, speed=speed, lang=lang)
        assert rate == SAMPLE_RATE, rate
        return _trim(audio.astype(np.float32))
