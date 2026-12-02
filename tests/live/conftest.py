import sys
from pathlib import Path

src = Path(__file__).resolve().parents[2] / "src"
for folder in ("live", "model", "pipeline"):
    sys.path.insert(0, str(src / folder))
