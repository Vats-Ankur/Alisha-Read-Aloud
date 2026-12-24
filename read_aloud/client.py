"""Talk to a running Read Aloud from the command line (used by the File Explorer menu)."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

DETACHED = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def _url(port: int, path: str) -> str:
    return f"http://127.0.0.1:{port}{path}"


def is_running(port: int) -> bool:
    try:
        with urllib.request.urlopen(_url(port, "/status"), timeout=1) as resp:
            return json.load(resp).get("app") == "read_aloud"
    except (OSError, ValueError):
        return False


def start_app() -> None:
    """Start Read Aloud in the background: the packaged .exe, or pythonw -m read_aloud in development."""
    if getattr(sys, "frozen", False):
        cmd = [sys.executable]
    else:
        from .config import PROJECT_ROOT
        pythonw = sys.executable.replace("python.exe", "pythonw.exe")
        cmd = [pythonw, str(PROJECT_ROOT / "run_read_aloud.pyw")]
    subprocess.Popen(cmd, creationflags=DETACHED, close_fds=True)


def send_text(text: str, port: int, source: str = "explorer", wait_s: float = 40) -> None:
    """Send text to Read Aloud, starting the app first if it is not running."""
    if not is_running(port):
        start_app()
        end = time.monotonic() + wait_s
        while not is_running(port):
            if time.monotonic() > end:
                raise RuntimeError("Read Aloud did not start in time.")
            time.sleep(0.5)
    data = json.dumps({"text": text, "source": source}).encode("utf-8")
    req = urllib.request.Request(_url(port, "/speak"), data=data, headers={"Content-Type": "application/json"})
    # The voice may still be loading just after start: retry a few times.
    for attempt in range(30):
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                if json.load(resp).get("ok"):
                    return
        except urllib.error.HTTPError as exc:
            if exc.code != 503:
                raise
        time.sleep(0.5)
    raise RuntimeError("Read Aloud is running but did not accept the text.")
