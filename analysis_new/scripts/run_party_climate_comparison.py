"""Compare party-only, climate-only, and joint-cue metrics over paired splits."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.political_alignment import run

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--splits", type=int, default=1000)
    args = parser.parse_args()
    print(json.dumps(run(args.splits), indent=2))
