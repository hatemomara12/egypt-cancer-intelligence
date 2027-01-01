"""Task 04 Runner Wrapper: Executes `src/gis/compute_accessibility.py`.

Run from project root:
    python src/gis/run_spatial_accessibility.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.gis.compute_accessibility import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
