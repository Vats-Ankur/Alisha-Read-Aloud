"""Settings window: voice, speed, hotkey, floating button and smart punctuation."""

from __future__ import annotations

import threading
from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton,
                               QSlider, QVBoxLayout)

from . import APP_NAME, AUTHOR, __version__, smart_punct, winapi
from .config import Settings

VOICE_NAMES = {
    "af": "American", "bf": "British", "hf": "Hindi accent",
}


def voice_label(voice: str) -> str:
    accent = VOICE_NAMES.get(voice[:2], voice[:2])
    return f"{voice[3:].capitalize()} ({accent})" + ("  ★ default" if voice == "af_heart" else "")


class SettingsDialog(QDialog):
    preview = Signal(str, float)          # voice, speed
    _models_loaded = Signal(list)
    _pull_progress = Signal(int)
    _pull_done = Signal(str)              # "" on success, else the error

    def __init__(self, settings: Settings, voices: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME}: Settings")
        self.setMinimumWidth(460)
        self.original = settings

        # Voice
        self.voice = QComboBox()
        for v in voices or [settings.voice]:
            self.voice.addItem(voice_label(v), v)
        self.voice.setCurrentIndex(max(0, self.voice.findData(settings.voice)))
        self.speed = QSlider(Qt.Horizontal, minimum=6, maximum=16, value=round(settings.speed * 10))
        self.speed_label = QLabel()
        self.speed.valueChanged.connect(lambda v: self.speed_label.setText(f"{v / 10:.1f}×"))
        self.speed.valueChanged.emit(self.speed.value())
        preview = QPushButton("▶ Preview")
        preview.clicked.connect(lambda: self.preview.emit(self.voice.currentData(), self.speed.value() / 10))
        speed_row = QHBoxLayout()
        speed_row.addWidget(self.speed)
        speed_row.addWidget(self.speed_label)
        voice_row = QHBoxLayout()
        voice_row.addWidget(self.voice, 1)
        voice_row.addWidget(preview)
        voice_box = QGroupBox("Voice")
        voice_form = QFormLayout(voice_box)
        voice_form.addRow("Voice", voice_row)
        voice_form.addRow("Speed", speed_row)

        # Reading
        self.hotkey = QLineEdit(settings.hotkey)
        self.hotkey.setPlaceholderText("e.g. Ctrl+Alt+A")
        self.floating = QCheckBox("Show the Read Aloud button after selecting text")
        self.floating.setChecked(settings.floating_button)
        read_box = QGroupBox("Reading")
        read_form = QFormLayout(read_box)
        read_form.addRow("Hotkey", self.hotkey)
        read_form.addRow(self.floating)
        read_form.addRow(QLabel("<small>A new hotkey takes effect after restarting Read Aloud.</small>"))

        # Smart punctuation
        self.smart = QCheckBox("Smart punctuation (uses Ollama on this PC)")
        self.smart.setChecked(settings.smart_punctuation)
        self.model = QComboBox()
        self.model.addItem("Automatic (best installed model)", "")
        self.ollama_status = QLabel("Checking Ollama…")
        self.ollama_status.setWordWrap(True)
        self.pull_btn = QPushButton(f"Download {smart_punct.FALLBACK_MODEL} (about 2 GB)")
        self.pull_btn.hide()
        self.pull_btn.clicked.connect(self._pull)
        self.pull_bar = QProgressBar()
        self.pull_bar.hide()
        smart_box = QGroupBox("Smart punctuation")
        smart_form = QFormLayout(smart_box)
        smart_form.addRow(self.smart)
        smart_form.addRow("Model", self.model)
        smart_form.addRow(self.ollama_status)
        smart_form.addRow(self.pull_btn)
        smart_form.addRow(self.pull_bar)
        smart_form.addRow(QLabel("<small>Only used for text that has little or no punctuation. "
                                 "If the model changes any word, the original text is read.</small>"))

        # Office web add-in
        self.office_origin = QLineEdit(settings.office_addin_origin)
        self.office_origin.setPlaceholderText("https://<user>.github.io")
        office_box = QGroupBox("Office web add-in (advanced)")
        office_form = QFormLayout(office_box)
        office_form.addRow("Add-in host", self.office_origin)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        about = QLabel(f"<small>{APP_NAME} {__version__} · by {AUTHOR} · free and open source (GPL-3.0) · "
                       f'<a href="https://github.com/Vats-Ankur/Read-Aloud">GitHub</a></small>')
        about.setOpenExternalLinks(True)
        layout = QVBoxLayout(self)
        for w in (voice_box, read_box, smart_box, office_box, about, buttons):
            layout.addWidget(w)

        self._models_loaded.connect(self._show_models)
        self._pull_progress.connect(self.pull_bar.setValue)
        self._pull_done.connect(self._pull_finished)
        self._load_models()

    # --- Ollama -----------------------------------------------------------------
    def _load_models(self) -> None:
        url = self.original.ollama_url
        threading.Thread(target=lambda: self._models_loaded.emit(smart_punct.installed_models(url)),
                         daemon=True).start()

    def _show_models(self, models: list) -> None:
        while self.model.count() > 1:
            self.model.removeItem(1)
        for m in sorted(models, key=lambda m: m.get("size", 0)):
            self.model.addItem(f"{m['name']}  ({m.get('size', 0) / 1e9:.1f} GB)", m["name"])
        self.model.setCurrentIndex(max(0, self.model.findData(self.original.ollama_model)))
        auto = smart_punct.pick_model(models)
        if not models:
            self.ollama_status.setText("Ollama is not running or has no models. Start Ollama to use this feature.")
        elif auto:
            self.ollama_status.setText(f"Ollama is running. Automatic choice: <b>{auto}</b>.")
        else:
            self.ollama_status.setText("Ollama is running, but no suitable model is installed.")
        self.pull_btn.setVisible(bool(models) and smart_punct.FALLBACK_MODEL not in [m["name"] for m in models])

    def _pull(self) -> None:
        answer = QMessageBox.question(
            self, APP_NAME,
            f"Download {smart_punct.FALLBACK_MODEL} (about 2 GB) from the Ollama library? "
            "It is a small, fast model for smart punctuation.")
        if answer != QMessageBox.Yes:
            return
        self.pull_btn.setEnabled(False)
        self.pull_bar.show()
        url = self.original.ollama_url

        def work():
            try:
                smart_punct.pull_model(url, on_progress=self._pull_progress.emit)
                self._pull_done.emit("")
            except Exception as exc:
                self._pull_done.emit(str(exc))
        threading.Thread(target=work, daemon=True).start()

    def _pull_finished(self, error: str) -> None:
        self.pull_bar.hide()
        self.pull_btn.setEnabled(True)
        if error:
            QMessageBox.warning(self, APP_NAME, f"Download failed: {error}")
        self._load_models()

    # --- save -------------------------------------------------------------------
    def _save(self) -> None:
        try:
            winapi.parse_hotkey(self.hotkey.text())
        except (ValueError, KeyError):
            QMessageBox.warning(self, APP_NAME, "Use a hotkey like Ctrl+Alt+A or Ctrl+Shift+F9.")
            return
        origin = self.office_origin.text().strip().rstrip("/")
        if origin and not origin.startswith("https://"):
            QMessageBox.warning(self, APP_NAME, "The add-in host must start with https://")
            return
        self.result_settings = replace(
            self.original,
            voice=self.voice.currentData(),
            speed=self.speed.value() / 10,
            hotkey=self.hotkey.text().strip(),
            floating_button=self.floating.isChecked(),
            smart_punctuation=self.smart.isChecked(),
            ollama_model=self.model.currentData() or "",
            office_addin_origin=origin,
        )
        self.accept()
