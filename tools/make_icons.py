"""Render the Read Aloud logo (assets/logo.svg, plus assets/logo-small.svg for tiny sizes)
at every size the project needs: app, tray, installer, browser extension and Office add-ins.

    .venv\\Scripts\\python.exe tools\\make_icons.py
"""

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SMALL_LIMIT = 32          # at 32 px and below the simplified drawing stays crisp


def render(size: int) -> QImage:
    svg = ASSETS / ("logo-small.svg" if size <= SMALL_LIMIT else "logo.svg")
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    QSvgRenderer(str(svg)).render(p, QRectF(0, 0, size, size))
    p.end()
    return img


def write_ico(path: Path, sizes: list[int]) -> None:
    """A real multi-size .ico (PNG-compressed entries), so Windows picks a sharp image at every scale."""
    import struct
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    blobs = []
    for s in sizes:
        data = QByteArray()
        buf = QBuffer(data)
        buf.open(QIODevice.WriteOnly)
        render(s).save(buf, "PNG")
        blobs.append((s, bytes(data)))
    header = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    entries, images = b"", b""
    for s, blob in blobs:
        dim = 0 if s >= 256 else s
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
        images += blob
    path.write_bytes(header + entries + images)


def write_banner(path: Path, scale: int) -> None:
    """GitHub banner: banner.svg (background, wordmark) with the logo drawn on top.
    GitHub won't load an image nested inside an SVG, so the README uses this PNG."""
    w, h = 1280 * scale, 400 * scale
    img = QImage(w, h, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    QSvgRenderer(str(ASSETS / "banner.svg")).render(p, QRectF(0, 0, w, h))
    QSvgRenderer(str(ASSETS / "logo.svg")).render(p, QRectF(96 * scale, 80 * scale, 240 * scale, 240 * scale))
    p.end()
    img.save(str(path))


def main() -> None:
    QGuiApplication([])
    targets = {
        ROOT / "browser-extension" / "src" / "icons": [16, 32, 48, 128],
        ROOT / "office-addin" / "web" / "assets": [16, 32, 64, 80],
        ROOT / "office-addin" / "desktop": [32],
        ASSETS: [64, 256, 512],
    }
    for folder, sizes in targets.items():
        folder.mkdir(parents=True, exist_ok=True)
        for size in sizes:
            render(size).save(str(folder / f"icon{size}.png"))
    write_ico(ASSETS / "read_aloud.ico", [16, 20, 24, 32, 40, 48, 64, 128, 256])
    write_banner(ASSETS / "banner.png", scale=2)
    print("Icons written.")


if __name__ == "__main__":
    main()
