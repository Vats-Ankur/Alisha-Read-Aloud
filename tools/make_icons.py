"""Draw the Alisha icon (purple circle with a white "A") at every size the project needs.

    .venv\\Scripts\\python.exe tools\\make_icons.py
"""

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter

ROOT = Path(__file__).resolve().parent.parent
ACCENT = "#7c5cff"


def draw(size: int) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(ACCENT))
    pad = max(1, size / 32)
    p.drawEllipse(QRectF(pad, pad, size - 2 * pad, size - 2 * pad))
    p.setPen(QColor("white"))
    font = QFont("Segoe UI")
    font.setPixelSize(round(size * 0.62))
    font.setBold(True)
    p.setFont(font)
    p.drawText(QRectF(0, 0, size, size * 0.98), Qt.AlignCenter, "A")
    p.end()
    return img


def main() -> None:
    QGuiApplication([])
    targets = {
        ROOT / "browser-extension" / "src" / "icons": [16, 32, 48, 128],
        ROOT / "office-addin" / "web" / "assets": [16, 32, 64, 80],
        ROOT / "office-addin" / "desktop": [32],
        ROOT / "assets": [256],
    }
    for folder, sizes in targets.items():
        folder.mkdir(parents=True, exist_ok=True)
        for size in sizes:
            draw(size).save(str(folder / f"icon{size}.png"))
    draw(256).save(str(ROOT / "assets" / "alisha.ico"))   # Qt writes multi-format ICO via its plugin
    print("Icons written.")


if __name__ == "__main__":
    main()
