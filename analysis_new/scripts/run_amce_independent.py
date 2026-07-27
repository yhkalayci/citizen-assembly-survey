"""Run AMCEs for the original independently randomized conditions."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.amce import run

if __name__ == "__main__":
    run("independent")
