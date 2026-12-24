"""Build the browser extension for Chromium browsers (Chrome, Edge, Brave) and for Firefox.

    .venv\\Scripts\\python.exe tools\\build_extension.py

Output: dist/extension-chromium/ and dist/extension-firefox/ (load unpacked), plus .zip files
ready for the Chrome Web Store, Edge Add-ons and addons.mozilla.org.
"""

import json
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "browser-extension" / "src"
DIST = ROOT / "dist"
# Do not change this once the add-on is on addons.mozilla.org: a new ID is a different add-on.
FIREFOX_ID = "read-aloud@vats-ankur.github.io"


def app_version() -> str:
    text = (ROOT / "read_aloud" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__ = "([^"]+)"', text).group(1)


def manifest(target: str) -> dict:
    m = json.loads((ROOT / "browser-extension" / "manifest.base.json").read_text(encoding="utf-8"))
    m["version"] = app_version()  # read_aloud/__init__.py is the one place the version is set
    if target == "chromium":
        m["background"] = {"service_worker": "background.js"}
        m["minimum_chrome_version"] = "116"
    else:
        m["background"] = {"scripts": ["background.js"]}
        m["browser_specific_settings"] = {"gecko": {
            "id": FIREFOX_ID,
            "strict_min_version": "128.0",
            "data_collection_permissions": {"required": ["none"]},
        }}
    return m


def build(target: str) -> Path:
    out = DIST / f"extension-{target}"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(SRC, out)
    (out / "manifest.json").write_text(json.dumps(manifest(target), indent=2), encoding="utf-8")
    archive = DIST / f"read-aloud-extension-{target}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for file in sorted(out.rglob("*")):
            if file.is_file():
                z.write(file, file.relative_to(out).as_posix())
    return out


if __name__ == "__main__":
    for target in ("chromium", "firefox"):
        print("built", build(target))
