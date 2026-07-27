"""Generate sample-composition and standardized-difference tables."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.descriptives import run


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
