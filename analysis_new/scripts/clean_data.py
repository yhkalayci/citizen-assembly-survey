"""Normalize and audit all raw survey exports."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.cleaning import clean

if __name__ == "__main__":
    print(json.dumps(clean()["output_counts"], indent=2))

