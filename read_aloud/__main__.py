"""Start Read Aloud.

    pythonw -m read_aloud                     start the tray app
    pythonw -m read_aloud --read-file PATH    read a .txt/.md/.docx/.pdf file (File Explorer menu)
"""

import argparse
import logging
import sys

from .config import PROJECT_ROOT, Settings


def setup_logging() -> None:
    """Log what the app decides (never the text it reads) to logs\\read_aloud.log."""
    log_dir = PROJECT_ROOT / "logs" if not getattr(sys, "frozen", False) else None
    if log_dir is None:
        from .config import APP_DIR
        log_dir = APP_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=log_dir / "read_aloud.log", level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    # The pronunciation library warns on every sentence about a harmless word-count check.
    logging.getLogger("phonemizer").setLevel(logging.ERROR)


def read_file(path: str) -> int:
    """Extract a file's text and hand it to the running app (starting it if needed)."""
    from . import client
    from .files import extract_text
    try:
        text = extract_text(path)
        if not text.strip():
            raise ValueError("The file has no readable text.")
        client.send_text(text, Settings.load().bridge_port, source="explorer")
        return 0
    except Exception as exc:  # show the problem; this runs without a console window
        logging.exception("read-file failed")
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(exc), "Read Aloud", 0x30)
        return 1


def run_app() -> int:
    from PySide6.QtCore import QDir, QLockFile
    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    from . import APP_NAME
    from .app import ReadAloudApp

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    from .ui import app_icon
    app.setWindowIcon(app_icon())          # settings, dialogs and message boxes show the logo

    lock = QLockFile(QDir.temp().filePath("read-aloud.lock"))
    if not lock.tryLock(100):
        QMessageBox.information(None, APP_NAME, "Read Aloud is already running. Look for its icon in the system tray.")
        return 0
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(None, APP_NAME, "No system tray was found.")
        return 1

    read_aloud = ReadAloudApp(app)  # noqa: F841  (keeps the app objects alive)
    return app.exec()


def main() -> int:
    from .config import migrate_legacy_folders
    migrate_legacy_folders()   # before logging creates the new folder
    setup_logging()
    parser = argparse.ArgumentParser(prog="read_aloud")
    parser.add_argument("--read-file", metavar="PATH", help="read a .txt, .md, .docx or .pdf file aloud")
    args = parser.parse_args()
    if args.read_file:
        return read_file(args.read_file)
    return run_app()


if __name__ == "__main__":
    sys.exit(main())
