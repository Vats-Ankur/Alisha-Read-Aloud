"""Draw the architecture diagram in a whiteboard (Miro-like) style: a dotted board, frames,
sticky notes and connectors. Writes assets/architecture.svg and assets/architecture.png.

    .venv\\Scripts\\python.exe tools\\make_diagram.py
"""

from __future__ import annotations

import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
W, H = 1650, 900
FONT = "Segoe UI, Inter, Helvetica, Arial, sans-serif"

YELLOW, BLUE, PINK, GREEN, ORANGE, VIOLET, MINT = (
    "#FFF59D", "#B3D4FF", "#FFC8E1", "#C8F2C2", "#FFD8A8", "#DCD1FF", "#BDF0E8")
INK, LINE = "#1E1E2A", "#4A4A5A"

out: list[str] = []


def add(s: str) -> None:
    out.append(s)


def board() -> None:
    add(f'<rect width="{W}" height="{H}" fill="#F4F4F1"/>')
    dots = []
    for y in range(12, H, 24):
        for x in range(12, W, 24):
            dots.append(f"M{x} {y}h0.01")
    add(f'<path d="{" ".join(dots)}" stroke="#D3D3CC" stroke-width="2.4" stroke-linecap="round"/>')


def frame(x, y, w, h, title) -> None:
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#FFFFFF" stroke="#E2E2DC" stroke-width="1.5"/>')
    add(f'<text x="{x + 2}" y="{y - 12}" font-family="{FONT}" font-size="17" font-weight="600" fill="#6B6B78">{escape(title)}</text>')


def sticky(x, y, w, h, color, title, lines, tilt=0.0, dashed=False) -> None:
    cx, cy = x + w / 2, y + h / 2
    add(f'<g transform="rotate({tilt} {cx} {cy})">')
    add(f'<rect x="{x + 3}" y="{y + 5}" width="{w}" height="{h}" rx="3" fill="#000000" fill-opacity="0.10"/>')
    stroke = f' stroke="{LINE}" stroke-width="2" stroke-dasharray="7 6"' if dashed else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{color}"{stroke}/>')
    ty = y + 32
    add(f'<text x="{x + 16}" y="{ty}" font-family="{FONT}" font-size="19" font-weight="700" fill="{INK}">{escape(title)}</text>')
    for i, line in enumerate(lines):
        add(f'<text x="{x + 16}" y="{ty + 26 + 21 * i}" font-family="{FONT}" font-size="15" fill="#3A3A48">{escape(line)}</text>')
    add("</g>")


def head(x, y, angle, color=LINE) -> None:
    a = math.radians(angle)
    L, S = 13, 6.5
    bx, by = x - L * math.cos(a), y - L * math.sin(a)
    p1 = (bx + S * math.sin(a), by - S * math.cos(a))
    p2 = (bx - S * math.sin(a), by + S * math.cos(a))
    add(f'<polygon points="{x},{y} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{color}"/>')


def curve(x1, y1, x2, y2, dashed=False, label=None, lx=None, ly=None) -> None:
    """Horizontal-ish bezier connector ending in an arrow pointing right."""
    mx = (x1 + x2) / 2
    dash = ' stroke-dasharray="8 7"' if dashed else ""
    add(f'<path d="M{x1} {y1} C{mx} {y1} {mx} {y2} {x2 - 6} {y2}" fill="none" stroke="{LINE}" stroke-width="2.4"{dash}/>')
    head(x2, y2, 0)
    if label:
        pill(lx, ly, label)


def poly(points, dashed=False, label=None, lx=None, ly=None) -> None:
    """Elbow connector through the points, arrow on the last segment."""
    (ax, ay), (bx, by) = points[-2], points[-1]
    angle = math.degrees(math.atan2(by - ay, bx - ax))
    d = 7 * math.cos(math.radians(angle)), 7 * math.sin(math.radians(angle))
    pts = points[:-1] + [(bx - d[0], by - d[1])]
    dash = ' stroke-dasharray="8 7"' if dashed else ""
    path = "M" + " L".join(f"{px:.1f} {py:.1f}" for px, py in pts)
    add(f'<path d="{path}" fill="none" stroke="{LINE}" stroke-width="2.4" stroke-linejoin="round"{dash}/>')
    head(bx, by, angle)
    if label:
        pill(lx, ly, label)


def pill(x, y, text) -> None:
    w = 9 * len(text) + 20
    add(f'<rect x="{x - w / 2}" y="{y - 14}" width="{w}" height="26" rx="13" fill="#FFFFFF" stroke="#CFCFD8"/>')
    add(f'<text x="{x}" y="{y + 5}" text-anchor="middle" font-family="{FONT}" font-size="14" fill="#4A4A5A">{escape(text)}</text>')


def build() -> str:
    board()
    add(f'<text x="40" y="52" font-family="{FONT}" font-size="30" font-weight="800" fill="{INK}">How Read Aloud fits together</text>')
    add(f'<text x="42" y="80" font-family="{FONT}" font-size="16" fill="#6B6B78">Every box runs on your own PC. No account, no API key, nothing sent to the cloud.</text>')

    # 1. entry points
    frame(40, 130, 340, 600, "1 · Where you start (not standalone)")
    starts = [
        ("Any Windows app", ["floating button after you select,", "or the Ctrl+Alt+A hotkey"]),
        ("Browser extension", ["right-click › Read Aloud", "Chrome · Edge · Brave · Firefox"]),
        ("Word & Outlook", ["desktop add-in: right-click", "menu and a ribbon group"]),
        ("Office on the web", ["web add-in for Word online", "and the new Outlook"]),
        ("File Explorer", ["right-click a .txt .md", ".docx or .pdf file"]),
    ]
    tilts = [-1.2, 0.9, -0.6, 1.1, -0.9]
    ys = [160, 274, 388, 502, 616]
    for (t, lines), y, tilt in zip(starts, ys, tilts):
        sticky(66, y, 288, 98, YELLOW, t, lines, tilt)

    # bridge
    sticky(470, 420, 236, 132, BLUE, "Local bridge", ["127.0.0.1 : 47821", "answers this PC only;", "web pages are refused"], 0.8)
    for y, ey in zip(ys[1:], (452, 474, 498, 520)):
        curve(354, y + 49, 470, ey)

    # the entry points only pass text on
    sticky(440, 610, 300, 118, ORANGE, "App required", ["Extensions, add-ins and menus", "only send text. Without the app", "running, nothing is read."], -0.7)

    # 2. the app
    frame(790, 130, 770, 470, "2 · Read Aloud app: must be installed and running (system tray)")
    sticky(826, 176, 216, 118, PINK, "Text clean-up", ["natural pauses, PDF line", "joins, headings, bullets,", "abbreviations, links"], -0.8)
    sticky(1072, 176, 216, 118, GREEN, "Smart punctuation", ["optional: adds missing", "full stops and commas", "(words never change)"], 0.7, dashed=True)
    sticky(1318, 176, 216, 118, VIOLET, "Kokoro voice", ["Kokoro-82M on ONNX", "Runtime + espeak-ng,", "voice af_heart, 24 kHz"], -0.6)
    sticky(826, 440, 216, 118, MINT, "Tray & mini player", ["controls the Reader: pause,", "skip, stop, speed; settings", "and voice preview"], 0.9)
    sticky(1072, 440, 216, 118, PINK, "Reader", ["prepares 3 sentences", "ahead; pause, skip and", "stop react in 50 ms"], -0.7)
    sticky(1318, 440, 216, 118, ORANGE, "Your speakers", ["plays sentence by", "sentence, with the", "pauses built in"], 0.8)

    curve(354, 209, 826, 209, label="same app, no bridge", lx=590, ly=188)
    curve(706, 486, 826, 262, label="text", lx=760, ly=420)
    poly([(1042, 235), (1072, 235)])
    poly([(1288, 235), (1318, 235)])
    poly([(1426, 294), (1426, 360), (1180, 360), (1180, 440)], label="audio", lx=1300, ly=360)
    poly([(1042, 499), (1072, 499)])
    poly([(1288, 499), (1318, 499)])

    # 3. local helpers
    frame(790, 670, 770, 190, "3 · Helpers on this PC")
    sticky(1240, 702, 296, 124, ORANGE, "Voice model files", ["Kokoro-82M from Hugging Face,", "downloaded once with your OK,", "each file SHA-256 checked"], 0.6)
    sticky(826, 702, 330, 124, GREEN, "Ollama (if installed)", ["a small local model such as", "qwen2.5:3b; used only when", "smart punctuation is on"], -0.7, dashed=True)
    poly([(1536, 764), (1600, 764), (1600, 235), (1534, 235)], label="loads", lx=1600, ly=520)
    poly([(991, 702), (991, 636), (1057, 636), (1057, 330), (1180, 330), (1180, 294)], dashed=True)

    # legend
    add(f'<rect x="40" y="760" width="340" height="100" rx="6" fill="#FFFFFF" stroke="#E2E2DC"/>')
    add(f'<path d="M62 794 H130" stroke="{LINE}" stroke-width="2.4"/>')
    head(136, 794, 0)
    add(f'<text x="152" y="799" font-family="{FONT}" font-size="15" fill="#3A3A48">text and audio flow</text>')
    add(f'<path d="M62 830 H130" stroke="{LINE}" stroke-width="2.4" stroke-dasharray="8 7"/>')
    head(136, 830, 0)
    add(f'<text x="152" y="835" font-family="{FONT}" font-size="15" fill="#3A3A48">optional, off by default</text>')

    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f"<title>Read Aloud architecture</title>" + "".join(out) + "</svg>")


def main() -> None:
    svg = build()
    (ASSETS / "architecture.svg").write_text(svg, encoding="utf-8")
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    QGuiApplication([])
    scale = 2
    img = QImage(W * scale, H * scale, QImage.Format_ARGB32)
    img.fill(Qt.white)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, W * scale, H * scale))
    p.end()
    img.save(str(ASSETS / "architecture.png"))
    print("Diagram written.")


if __name__ == "__main__":
    main()
