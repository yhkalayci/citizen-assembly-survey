"""Run the quota panel-size and tolerance robustness grid."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.sampling_robustness import combine_cells, run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repetitions", type=int, default=100)
    parser.add_argument("--panel-size", type=int)
    parser.add_argument("--tolerance", type=int)
    parser.add_argument("--combine", action="store_true")
    parser.add_argument("--condition", default="climate_with_party")
    parser.add_argument("--output-tag")
    args = parser.parse_args()
    if args.combine:
        result = combine_cells(output_tag=args.output_tag, condition=args.condition)
    elif args.panel_size is not None and args.tolerance is not None:
        prefix = f"_{args.output_tag}" if args.output_tag else ""
        suffix = f"{prefix}_k{args.panel_size}_tol{args.tolerance}"
        result = run(
            args.repetitions, panel_sizes=(args.panel_size,), tolerances=(args.tolerance,),
            output_suffix=suffix, condition=args.condition, output_tag=args.output_tag,
        )
    else:
        result = run(
            args.repetitions, condition=args.condition, output_tag=args.output_tag,
        )
    print(json.dumps(result, indent=2))
