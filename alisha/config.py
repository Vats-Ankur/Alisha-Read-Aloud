"""Settings and file locations."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "Alisha"
SETTINGS_FILE = APP_DIR / "settings.json"


def models_dir() -> Path:
    """Where the Kokoro model lives: ALISHA_MODELS, the project's models folder, or the user's app data."""
    if env := os.environ.get("ALISHA_MODELS"):
        return Path(env)
    dev = PROJECT_ROOT / "models"
    if (dev / "kokoro-v1.0.onnx").exists():
        return dev
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Alisha" / "models"


@dataclass
class Settings:
    voice: str = "af_heart"
    speed: float = 1.0
    hotkey: str = "Ctrl+Alt+A"
    floating_button: bool = True
    smart_punctuation: bool = False       # optional Ollama clean-up of unpunctuated text
    ollama_model: str = ""                # "" = pick a suitable installed model automatically
    ollama_url: str = "http://127.0.0.1:11434"
    bridge_port: int = 47821              # local port for the browser extension and add-ins
    office_addin_origin: str = ""         # https origin hosting the Office web add-in, e.g. GitHub Pages

    @classmethod
    def load(cls) -> "Settings":
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
