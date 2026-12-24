"""Widgets: the floating "Read Aloud" button, the mini player, the app icon and the selection watcher."""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import winapi
from .config import Settings

log = logging.getLogger("read_aloud")
ACCENT = "#7c5cff"
NO_FOCUS_FLAGS = (Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)


def assets_dir() -> Path:
    """assets/ in the source tree, or the copy PyInstaller bundles next to the code."""
    bundled = getattr(sys, "_MEIPASS", None)
    return Path(bundled) / "assets" if bundled else Path(__file__).resolve().parent.parent / "assets"


_icon: QIcon | None = None


def app_icon() -> QIcon:
    """The Read Aloud logo, the same one used by the installer, the extension and the Office add-ins."""
    global _icon
    if _icon is None:
        _icon = QIcon()
        folder = assets_dir()
        ico = folder / "read_aloud.ico"
        if ico.exists():
            _icon.addFile(str(ico))
        for size in (64, 256, 512):
            png = folder / f"icon{size}.png"
            if png.exists():
                _icon.addFile(str(png))
        if _icon.isNull():                       # assets missing: a plain fallback so the tray still works
            pix = QPixmap(64, 64)
            pix.fill(QColor(ACCENT))
            _icon = QIcon(pix)
    return _icon


def logo_pixmap(size: int) -> QPixmap:
    return app_icon().pixmap(size, size)


# Windows where a drag is never a text selection: desktop, taskbar, File Explorer, start menu.
NOT_TEXT_WINDOWS = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "CabinetWClass",
                    "Windows.UI.Core.CoreWindow", "NotifyIconOverflowWindow", "TopLevelWindowForOverflowXamlIsland"}


class SelectionWatcher(QObject):
    """Watches the mouse and emits `selected` after a gesture that usually selects text:
    a drag inside a window (that did not move the window), or a double-click.

    The mouse pointer's shape is not used: Chrome, PDF viewers and custom pointer
    styles all report different text cursors."""
    selected = Signal(QPoint)
    pressed = Signal(QPoint)

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self._down = False
        self._down_pos = QPoint()
        self._down_at = 0.0
        self._down_window = 0
        self._down_rect = (0, 0, 0, 0)
        self._last_up = 0.0
        self._last_up_pos = QPoint()
        self._timer = QTimer(self, interval=25, timeout=self._poll)
        self._timer.start()

    def _poll(self) -> None:
        down = winapi.left_button_down()
        pos = QCursor.pos()
        if down and not self._down:
            self._down, self._down_pos, self._down_at = True, pos, time.monotonic()
            self._down_window = winapi.window_under_cursor()
            self._down_rect = winapi.window_rect(self._down_window)
            self.pressed.emit(pos)
        elif not down and self._down:
            self._down = False
            self._on_release(pos)

    def _on_release(self, pos: QPoint) -> None:
        now = time.monotonic()
        cls = winapi.window_class(self._down_window)
        moved = (pos - self._down_pos).manhattanLength() > 10 and now - self._down_at > 0.12
        double = (now - self._last_up) * 1000 < winapi.double_click_ms() and \
            (pos - self._last_up_pos).manhattanLength() < 6
        self._last_up, self._last_up_pos = now, pos
        window_moved = winapi.window_rect(self._down_window) != self._down_rect
        own = winapi.foreground_is_own_process() or winapi.window_is_own(self._down_window)
        show = (moved or double) and not window_moved and not own and cls not in NOT_TEXT_WINDOWS
        if moved or double:
            log.info("release: window=%s moved=%s double=%s window_moved=%s own=%s -> show=%s",
                     cls, moved, double, window_moved, own, show)
        if show:
            self.selected.emit(pos)


class FloatingButton(QWidget):
    """A small button that appears next to selected text. It never takes focus, so the
    app with the selection stays active and can copy it."""
    clicked = Signal()

    def __init__(self):
        super().__init__(None, NO_FOCUS_FLAGS)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        button = QPushButton("  Read Aloud", self)
        button.setIcon(app_icon())
        button.setIconSize(QSize(18, 18))
        button.setCursor(Qt.PointingHandCursor)
        button.setToolTip("Read the selected text aloud")
        button.setStyleSheet(
            "QPushButton{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #4B2BC9,stop:0.55 #7C5CFF,stop:1 #C05CE8);"
            "color:white;border:none;border-radius:14px;padding:5px 13px 5px 8px;font:600 10pt 'Segoe UI';}"
            "QPushButton:hover{background:#6a48f5;}")
        button.clicked.connect(self._on_click)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(button)
        self._hide_timer = QTimer(self, singleShot=True, interval=4000, timeout=self.hide)

    def show_at(self, pos: QPoint) -> None:
        self.adjustSize()
        screen = QGuiApplication.screenAt(pos) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        x = min(max(pos.x() + 12, area.left()), area.right() - self.width())
        y = pos.y() + 18
        if y + self.height() > area.bottom():
            y = pos.y() - self.height() - 12
        self.move(x, y)
        self.show()
        self.raise_()
        self._hide_timer.start()

    def hide_unless_under(self, pos: QPoint) -> None:
        if self.isVisible() and not self.frameGeometry().contains(pos):
            self.hide()

    def _on_click(self) -> None:
        self.hide()
        self.clicked.emit()


class MiniPlayer(QWidget):
    """Shows the sentence being read, with pause, skip, stop and speed controls."""
    toggle = Signal()
    skip = Signal()
    stop = Signal()
    speed_changed = Signal(float)

    def __init__(self, speed: float):
        super().__init__(None, NO_FOCUS_FLAGS)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.speed = speed
        self._drag_from: QPoint | None = None

        panel = QWidget(self)
        panel.setObjectName("panel")
        panel.setStyleSheet(
            "#panel{background:#1f1d2b;border-radius:14px;border:1px solid #3a3650;}"
            "QLabel{color:#e9e6ff;font:10pt 'Segoe UI';}"
            "QPushButton{background:#2e2a40;color:white;border:none;border-radius:8px;"
            "min-width:30px;min-height:28px;font:11pt 'Segoe UI';}"
            f"QPushButton:hover{{background:{ACCENT};}}")
        self.logo = QLabel()
        self.logo.setPixmap(logo_pixmap(20))
        self.title = QLabel("Read Aloud")
        self.title.setStyleSheet(f"color:{ACCENT};font:700 10pt 'Segoe UI';")
        self.progress = QLabel("")
        self.progress.setStyleSheet("color:#9a95b8;font:9pt 'Segoe UI';")
        self.text = QLabel("")
        self.text.setWordWrap(True)
        self.text.setMinimumHeight(52)

        def button(label: str, tip: str, slot) -> QPushButton:
            b = QPushButton(label)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(slot)
            return b

        self.pause_btn = button("⏸", "Pause / resume", self.toggle.emit)
        self.speed_label = QLabel(self._speed_text())
        self.speed_label.setAlignment(Qt.AlignCenter)
        self.speed_label.setMinimumWidth(44)
        controls = QHBoxLayout()
        for w in (self.pause_btn, button("⏭", "Next sentence", self.skip.emit),
                  button("⏹", "Stop", self.stop.emit)):
            controls.addWidget(w)
        controls.addStretch()
        controls.addWidget(button("−", "Slower", lambda: self._change_speed(-0.1)))
        controls.addWidget(self.speed_label)
        controls.addWidget(button("+", "Faster", lambda: self._change_speed(0.1)))
        controls.addWidget(button("✕", "Hide", self.hide))

        header = QHBoxLayout()
        header.addWidget(self.logo)
        header.addWidget(self.title)
        header.addStretch()
        header.addWidget(self.progress)
        inner = QVBoxLayout(panel)
        inner.setContentsMargins(14, 10, 14, 10)
        inner.addLayout(header)
        inner.addWidget(self.text)
        inner.addLayout(controls)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(panel)
        self.setFixedWidth(400)
        self._hide_timer = QTimer(self, singleShot=True, interval=3000, timeout=self.hide)

    def _speed_text(self) -> str:
        return f"{self.speed:.1f}×"

    def _change_speed(self, delta: float) -> None:
        self.speed = round(min(1.6, max(0.6, self.speed + delta)), 1)
        self.speed_label.setText(self._speed_text())
        self.speed_changed.emit(self.speed)

    def show_sentence(self, index: int, total: int, text: str) -> None:
        self.progress.setText(f"{index + 1} / {total}")
        self.text.setText(text)
        self._hide_timer.stop()
        if not self.isVisible():
            self.adjustSize()
            area = QGuiApplication.primaryScreen().availableGeometry()
            self.move(area.right() - self.width() - 16, area.bottom() - self.sizeHint().height() - 16)
            self.show()

    def set_state(self, state: str) -> None:
        self.pause_btn.setText("▶" if state == "paused" else "⏸")
        if state == "idle":
            self.progress.setText("Done")
            self._hide_timer.start()

    # Drag the panel by any empty area.
    def mousePressEvent(self, e):
        self._drag_from = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_from is not None:
            self.move(e.globalPosition().toPoint() - self._drag_from)

    def mouseReleaseEvent(self, e):
        self._drag_from = None
