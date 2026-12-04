"""Make `app` (backend/) and `collectors` (repo root) importable under unittest."""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
for p in (str(BACKEND), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)
FIXTURES = Path(__file__).resolve().parent / "fixtures"
REAL_SAMPLES = ROOT / "data" / "samples"
