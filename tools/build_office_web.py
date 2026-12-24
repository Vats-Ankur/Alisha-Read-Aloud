"""Build the Office web add-in with its host address filled in.

    .venv\\Scripts\\python.exe tools\\build_office_web.py --base-url https://<user>.github.io/<repo>/office-addin

The add-in's pages must be served over HTTPS (Office's rule). The simplest free host is
GitHub Pages: publish dist/office-web/ there, then sideload manifest.word.xml in Word and
manifest.outlook.xml in Outlook. Put the base URL's origin (e.g. https://<user>.github.io)
into Read Aloud's Settings > Office web add-in host, so the app accepts its requests.
"""

import argparse
import shutil
from pathlib import Path
from urllib.parse import urlparse
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "office-addin" / "web"
OUT = ROOT / "dist" / "office-web"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True, help="HTTPS address where the add-in files are hosted")
    parser.add_argument("--support-url", default="https://github.com/")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    if urlparse(base).scheme != "https":
        raise SystemExit("The base URL must start with https:// (Office only loads add-ins over HTTPS).")

    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns("manifest.*.xml"))
    for name in ("manifest.word.xml", "manifest.outlook.xml"):
        text = (SRC / name).read_text(encoding="utf-8")
        text = text.replace("{{BASE_URL}}", base).replace("{{SUPPORT_URL}}", args.support_url)
        ElementTree.fromstring(text.encode("utf-8"))      # fail early on malformed XML
        (OUT / name).write_text(text, encoding="utf-8")
    origin = f"{urlparse(base).scheme}://{urlparse(base).netloc}"
    print(f"Built {OUT}\nAdd-in host to enter in Read Aloud's settings: {origin}")


if __name__ == "__main__":
    main()
