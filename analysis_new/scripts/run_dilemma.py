"""Run the party-versus-climate cross-cue dilemma analysis."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ca_analysis.dilemma import run


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
