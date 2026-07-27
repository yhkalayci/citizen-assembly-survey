"""Run all condition-specific AMCE analyses."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.amce import run

if __name__ == "__main__":
    print(json.dumps(run("all"), indent=2))

