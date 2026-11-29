import sys
from pathlib import Path

src = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(src / "model"))
sys.path.insert(0, str(src / "pipeline"))
