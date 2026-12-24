"""Download the Kokoro-82M ONNX model and the English female voices from Hugging Face.

Every file is checked against its published SHA-256 checksum. Run from the project root:

    .venv\\Scripts\\python.exe tools\\download_models.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from read_aloud.config import PROJECT_ROOT  # noqa: E402
from read_aloud.models import REPO, REVISION, download  # noqa: E402

if __name__ == "__main__":
    target = PROJECT_ROOT / "models"
    print(f"Fetching from {REPO} @ {REVISION[:8]} into {target}")
    last = [-1]

    def show(pct, name):
        if pct // 10 != last[0]:
            last[0] = pct // 10
            print(f"  {pct:3d}%  {name}")
    download(target, show)
    print("All files verified.")
