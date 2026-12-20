"""Start ALISHA Read-a-Loud from a source checkout (no console window).

    .venv\\Scripts\\pythonw.exe run_alisha.pyw [--read-file PATH]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from alisha.__main__ import main  # noqa: E402

sys.exit(main())
