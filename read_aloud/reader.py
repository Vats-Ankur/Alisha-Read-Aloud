"""Reads text aloud: one thread makes speech a few sentences ahead, another plays it.

Speech starts as soon as the first sentence is ready, and speed changes apply
to the next sentences that have not been made yet.
"""

from __future__ import annotations

import queue
import threading
import time
from typing import Callable

import numpy as np
import sounddevice as sd

from .engine import SAMPLE_RATE, Engine
from .text_prep import Segment, prepare

BLOCK = SAMPLE_RATE // 20          # write audio in 50 ms blocks so stop/pause react quickly
LOOKAHEAD = 3                      # sentences prepared ahead of the one playing
_END = object()


class Listener:
    """Callbacks the UI provides. They are called from worker threads."""

    def __init__(self, on_sentence: Callable[[int, int, str], None] = lambda i, n, t: None,
                 on_state: Callable[[str], None] = lambda s: None,
                 on_error: Callable[[str], None] = lambda e: None):
        self.on_sentence, self.on_state, self.on_error = on_sentence, on_state, on_error


class Reader:
    def __init__(self, engine: Engine, listener: Listener, voice: str = "af_heart", speed: float = 1.0):
        self.engine, self.listener = engine, listener
        self.voice, self.speed = voice, speed
        self._session = 0
        self._paused = threading.Event()
        self._skip = threading.Event()
        self._threads: list[threading.Thread] = []
        self.state = "idle"

    # --- controls -------------------------------------------------------
    def read(self, raw_text: str) -> bool:
        segments = prepare(raw_text)
        self.stop()
        if not segments:
            return False
        self._session += 1
        session = self._session
        chunks: queue.Queue = queue.Queue(maxsize=LOOKAHEAD)
        self._paused.clear()
        self._skip.clear()
        self._threads = [
            threading.Thread(target=self._make, args=(session, segments, chunks), daemon=True),
            threading.Thread(target=self._play, args=(session, len(segments), chunks), daemon=True),
        ]
        for t in self._threads:
            t.start()
        self._set_state("reading")
        return True

    def stop(self) -> None:
        self._session += 1
        self._paused.clear()
        for t in self._threads:
            t.join(timeout=2)
        self._threads = []
        if self.state != "idle":
            self._set_state("idle")

    def toggle_pause(self) -> None:
        if self.state == "reading":
            self._paused.set()
            self._set_state("paused")
        elif self.state == "paused":
            self._paused.clear()
            self._set_state("reading")

    def skip(self) -> None:
        self._skip.set()

    # --- workers --------------------------------------------------------
    def _alive(self, session: int) -> bool:
        return session == self._session

    def _put(self, session: int, chunks: queue.Queue, item) -> bool:
        while self._alive(session):
            try:
                chunks.put(item, timeout=0.1)
                return True
            except queue.Full:
                continue
        return False

    def _make(self, session: int, segments: list[Segment], chunks: queue.Queue) -> None:
        try:
            for index, seg in enumerate(segments):
                if not self._alive(session):
                    return
                audio = self.engine.synth(seg.text, self.voice, self.speed)
                if not self._put(session, chunks, (index, seg, audio)):
                    return
        except Exception as exc:  # report and end the reading instead of hanging
            self.listener.on_error(f"Speech failed: {exc}")
        self._put(session, chunks, _END)

    def _play(self, session: int, total: int, chunks: queue.Queue) -> None:
        try:
            with sd.OutputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32") as stream:
                while self._alive(session):
                    try:
                        item = chunks.get(timeout=0.1)
                    except queue.Empty:
                        continue
                    if item is _END:
                        break
                    index, seg, audio = item
                    self.listener.on_sentence(index, total, seg.text)
                    self._skip.clear()
                    silence = np.zeros(int(SAMPLE_RATE * seg.pause), dtype=np.float32)
                    for clip in (audio, silence):
                        if not self._write(session, stream, clip):
                            break
        except Exception as exc:
            self.listener.on_error(f"Audio playback failed: {exc}")
        if self._alive(session):
            self._set_state("idle")

    def _write(self, session: int, stream: sd.OutputStream, clip: np.ndarray) -> bool:
        for start in range(0, len(clip), BLOCK):
            while self._paused.is_set() and self._alive(session):
                time.sleep(0.05)
            if not self._alive(session) or self._skip.is_set():
                return False
            stream.write(clip[start:start + BLOCK])
        return True

    def _set_state(self, state: str) -> None:
        self.state = state
        self.listener.on_state(state)
