"""The running app: tray menu, reading flow, local bridge, settings and smart punctuation."""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import QObject, QPoint, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon

from . import APP_NAME, models, smart_punct, winapi
from .bridge import BridgeServer, Handlers
from .config import Settings, models_dir
from .engine import Engine
from .files import SUPPORTED, extract_text
from .reader import Listener, Reader
from .ui import FloatingButton, MiniPlayer, SelectionWatcher, app_icon

log = logging.getLogger("read_aloud")
PREVIEW_TEXT = "Hello, this is Read Aloud. This is how I will sound when I read for you."


class Signals(QObject):
    """Carries events from worker threads to the Qt (UI) thread."""
    sentence = Signal(int, int, str)
    state = Signal(str)
    error = Signal(str)
    hotkey = Signal()
    hotkey_failed = Signal(str)
    grabbed = Signal(str)
    engine_ready = Signal(object)
    speak = Signal(str, str)          # text, source
    control = Signal(str)
    ready_text = Signal(str)          # text after optional smart punctuation
    need_models = Signal()
    download_progress = Signal(int)


class ReadAloudApp(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.settings = Settings.load()
        self.sig = Signals()
        self.engine: Engine | None = None
        self.reader: Reader | None = None
        self._grabbing = False
        self._settings_dialog = None

        self.player = MiniPlayer(self.settings.speed)
        self.button = FloatingButton()
        self.watcher = SelectionWatcher(self.settings)
        self.tray = QSystemTrayIcon(app_icon(), self)
        self._build_menu()
        self.tray.setToolTip(f"{APP_NAME}: loading voice…")
        self.tray.activated.connect(self._on_tray_click)
        self.tray.show()

        s = self.sig
        s.sentence.connect(self.player.show_sentence)
        s.state.connect(self.player.set_state)
        s.error.connect(self._notify)
        s.hotkey.connect(self.read_selection)
        s.hotkey_failed.connect(lambda m: self._notify(f"Hotkey not available: {m}"))
        s.grabbed.connect(self._on_grabbed)
        s.engine_ready.connect(self._on_engine)
        s.speak.connect(self.speak)
        s.control.connect(self._on_control)
        s.ready_text.connect(self._read_now)
        s.need_models.connect(self._ask_download)
        s.download_progress.connect(self._on_download_progress)
        self.player.toggle.connect(lambda: self._on_control("pause"))
        self.player.skip.connect(lambda: self._on_control("skip"))
        self.player.stop.connect(lambda: self._on_control("stop"))
        self.player.speed_changed.connect(self._on_speed)
        self.button.clicked.connect(self.read_selection)
        self.watcher.selected.connect(self._on_selected)
        self.watcher.pressed.connect(self.button.hide_unless_under)

        self.hotkey = winapi.HotkeyThread(self.settings.hotkey, s.hotkey.emit, s.hotkey_failed.emit)
        self.hotkey.start()
        self._start_bridge()
        threading.Thread(target=self._load_engine, daemon=True).start()
        if self.settings.smart_punctuation:
            threading.Thread(target=self._warm_ollama, daemon=True).start()

    # --- setup ----------------------------------------------------------------
    def _build_menu(self) -> None:
        menu = QMenu()
        menu.addAction(f"Read selection\t{self.settings.hotkey}", self.read_selection)
        menu.addAction("Read clipboard", lambda: self.speak(winapi.read_clipboard_text(), "clipboard"))
        menu.addAction("Read a file…", self._read_file_dialog)
        menu.addSeparator()
        menu.addAction("Pause / resume", lambda: self._on_control("pause"))
        menu.addAction("Stop", lambda: self._on_control("stop"))
        menu.addSeparator()
        self.button_action = QAction("Show button after selecting text", menu, checkable=True)
        self.button_action.setChecked(self.settings.floating_button)
        self.button_action.toggled.connect(lambda on: self._update(floating_button=on))
        menu.addAction(self.button_action)
        self.smart_action = QAction("Smart punctuation (Ollama)", menu, checkable=True)
        self.smart_action.setChecked(self.settings.smart_punctuation)
        self.smart_action.toggled.connect(lambda on: self._update(smart_punctuation=on))
        menu.addAction(self.smart_action)
        menu.addAction("Settings…", self.open_settings)
        menu.addSeparator()
        menu.addAction(f"Quit {APP_NAME}", self.quit)
        self.tray.setContextMenu(menu)
        self._menu = menu

    def _start_bridge(self) -> None:
        origins = (self.settings.office_addin_origin,) if self.settings.office_addin_origin else ()
        handlers = Handlers(
            speak=lambda text, source: self.sig.speak.emit(text, source),
            control=self.sig.control.emit,
            state=lambda: self.reader.state if self.reader else "loading",
        )
        try:
            self.bridge = BridgeServer(handlers, self.settings.bridge_port, origins)
            self.bridge.start()
        except OSError as exc:
            self.bridge = None
            self._notify(f"Port {self.settings.bridge_port} is busy ({exc.strerror}). "
                         "The browser extension and add-ins will not work.")

    def _load_engine(self) -> None:
        if not models.is_installed(models_dir()):
            self.sig.need_models.emit()
            return
        try:
            engine = Engine(models_dir())
            engine.synth("Ready.", self.settings.voice, 1.0)   # warm up: the first real reading starts faster
            self.sig.engine_ready.emit(engine)
        except Exception as exc:
            log.exception("engine load failed")
            self.sig.error.emit(f"Could not load the voice: {exc}")

    def _ask_download(self) -> None:
        answer = QMessageBox.question(
            None, APP_NAME,
            "Read Aloud needs its voice model before it can read (about 340 MB, downloaded once from "
            "Hugging Face and checked for integrity). After that it works fully offline.\n\nDownload it now?")
        if answer != QMessageBox.Yes:
            self.tray.setToolTip(f"{APP_NAME}: voice model not installed")
            self._notify("The voice model is not installed. Restart Read Aloud to download it.")
            return
        self.player.show_sentence(-1, 0, "Downloading the voice model…")
        self.player.progress.setText("0%")

        def work():
            try:
                models.download(models_dir(), lambda pct, name: self.sig.download_progress.emit(pct))
            except Exception as exc:
                log.exception("model download failed")
                self.sig.error.emit(f"Download failed: {exc}. Restart Read Aloud to try again.")
                return
            self._load_engine()
        threading.Thread(target=work, daemon=True).start()

    def _on_download_progress(self, pct: int) -> None:
        self.player.progress.setText(f"{pct}%")
        self.tray.setToolTip(f"{APP_NAME}: downloading the voice model ({pct}%)")

    def _warm_ollama(self) -> None:
        model = smart_punct.pick_model(smart_punct.installed_models(self.settings.ollama_url),
                                       self.settings.ollama_model)
        if model:
            smart_punct.warm_up(self.settings.ollama_url, model)

    def _on_engine(self, engine: Engine) -> None:
        self.engine = engine
        listener = Listener(self.sig.sentence.emit, self.sig.state.emit, self.sig.error.emit)
        self.reader = Reader(engine, listener, self.settings.voice, self.settings.speed)
        log.info("voice ready: %s on %s", self.settings.voice, engine.provider)
        self.tray.setToolTip(f"{APP_NAME}: ready ({self.settings.hotkey} reads the selection)")

    # --- reading ----------------------------------------------------------------
    def read_selection(self) -> None:
        if self._grabbing:
            return
        self._grabbing = True
        self.button.hide()

        def grab():
            try:
                self.sig.grabbed.emit(winapi.grab_selected_text())
            except Exception as exc:
                self.sig.error.emit(f"Could not read the selection: {exc}")
                self.sig.grabbed.emit("")
        threading.Thread(target=grab, daemon=True).start()

    def _on_grabbed(self, text: str) -> None:
        self._grabbing = False
        log.info("selection grabbed: %d characters", len(text))   # length only, never the text
        if not text.strip():
            self._notify("Nothing selected. Select some text first.")
            return
        self.speak(text, "selection")

    def speak(self, text: str, source: str = "app") -> None:
        """Entry point for every reading: selection, clipboard, file, extension or add-in."""
        if not text or not text.strip():
            self._notify("There is no text to read.")
            return
        if self.reader is None:
            self._notify("The voice is still loading. Try again in a moment.")
            return
        if self.settings.smart_punctuation and smart_punct.needs_punctuation(text):
            self.player.show_sentence(-1, 0, "Adding punctuation…")
            self.player.progress.setText("")
            threading.Thread(target=self._punctuate, args=(text,), daemon=True).start()
        else:
            self._read_now(text)

    def _punctuate(self, text: str) -> None:
        url = self.settings.ollama_url
        model = smart_punct.pick_model(smart_punct.installed_models(url), self.settings.ollama_model)
        if model is None:
            self.sig.error.emit("Smart punctuation: Ollama is not running or has no suitable model. "
                                "Reading the text as it is.")
            self.sig.ready_text.emit(text)
            return
        log.info("smart punctuation with %s", model)
        self.sig.ready_text.emit(smart_punct.punctuate(text, url, model))

    def _read_now(self, text: str) -> None:
        if self.reader and not self.reader.read(text):
            self._notify("There is nothing to read in that text.")

    def _read_file_dialog(self) -> None:
        patterns = " ".join(f"*{ext}" for ext in sorted(SUPPORTED))
        path, _ = QFileDialog.getOpenFileName(None, f"{APP_NAME}: read a file", "", f"Documents ({patterns})")
        if path:
            try:
                self.speak(extract_text(path), "file")
            except Exception as exc:
                self._notify(f"Could not read the file: {exc}")

    def _on_control(self, action: str) -> None:
        if not self.reader:
            return
        if action == "pause":
            self.reader.toggle_pause()
        elif action == "skip":
            self.reader.skip()
        elif action == "stop":
            self.reader.stop()

    def _on_speed(self, speed: float) -> None:
        self._update(speed=speed)

    def _on_selected(self, pos: QPoint) -> None:
        if self.settings.floating_button:
            self.button.show_at(pos)

    def _on_tray_click(self, reason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            self.open_settings()

    # --- settings ---------------------------------------------------------------
    def _update(self, **changes) -> None:
        for key, value in changes.items():
            setattr(self.settings, key, value)
        self.settings.save()
        self._apply_settings()

    def _apply_settings(self) -> None:
        s = self.settings
        if self.reader:
            self.reader.voice, self.reader.speed = s.voice, s.speed
        self.player.speed = s.speed
        self.player.speed_label.setText(f"{s.speed:.1f}×")
        self.button_action.setChecked(s.floating_button)
        self.smart_action.setChecked(s.smart_punctuation)
        if not s.floating_button:
            self.button.hide()

    def open_settings(self) -> None:
        from .settings_ui import SettingsDialog
        if self._settings_dialog is not None:
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return
        voices = self.engine.voices if self.engine else []
        dialog = SettingsDialog(self.settings, voices)
        dialog.preview.connect(self._preview)
        self._settings_dialog = dialog
        old_origin, old_smart = self.settings.office_addin_origin, self.settings.smart_punctuation
        if dialog.exec() and hasattr(dialog, "result_settings"):
            self.settings = dialog.result_settings
            self.watcher.settings = self.settings
            self.settings.save()
            self._apply_settings()
            if self.settings.office_addin_origin != old_origin:
                self._notify("Restart Read Aloud for the new Office add-in host to take effect.")
            if self.settings.smart_punctuation and not old_smart:
                threading.Thread(target=self._warm_ollama, daemon=True).start()
        self._settings_dialog = None

    def _preview(self, voice: str, speed: float) -> None:
        if not self.reader:
            return
        saved = self.reader.voice, self.reader.speed
        self.reader.voice, self.reader.speed = voice, speed
        self.reader.read(PREVIEW_TEXT)
        # Later readings use the saved settings again; the preview's sentence is already queued.
        threading.Timer(1.5, lambda: self._restore_voice(saved)).start()

    def _restore_voice(self, saved) -> None:
        if self.reader and self._settings_dialog is None:
            self.reader.voice, self.reader.speed = saved

    # --- misc ---------------------------------------------------------------------
    def _notify(self, message: str) -> None:
        log.info("notice: %s", message)
        self.tray.showMessage(APP_NAME, message, app_icon(), 4000)

    def quit(self) -> None:
        if self.reader:
            self.reader.stop()
        if self.bridge:
            self.bridge.stop()
        self.hotkey.stop()
        self.tray.hide()
        self.app.quit()
