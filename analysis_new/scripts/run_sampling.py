"""Run the omitted climate-concern panel experiment."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.sampling import run

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-size", type=int, default=40)
    parser.add_argument("--repetitions", type=int, default=250)
    parser.add_argument("--condition", default="climate_with_party")
    parser.add_argument("--output-tag")
    args = parser.parse_args()
    print(json.dumps(run(
        args.panel_size, args.repetitions,
        condition=args.condition, output_tag=args.output_tag,
    ), indent=2))
