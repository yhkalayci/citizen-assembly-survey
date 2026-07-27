"""Run direct-choice prediction, diagnostics, and comparison-source robustness."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.predictive_audit import run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--splits", type=int, default=20)
    args = parser.parse_args()
    print(json.dumps(run(args.splits), indent=2))
