"""Run the exact Flanigan et al. LEXIMIN replication on the joint pool."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ca_analysis.config import DEMOGRAPHIC_ATTRIBUTES
from ca_analysis.flanigan_leximin import run, run_all_regimes

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel-size", type=int, default=40)
    parser.add_argument("--repetitions", type=int, default=250)
    parser.add_argument("--include-party", action="store_true")
    parser.add_argument("--include-climate", action="store_true")
    parser.add_argument("--all-regimes", action="store_true")
    parser.add_argument("--condition", default="climate_with_party")
    parser.add_argument("--output-tag")
    args = parser.parse_args()
    if args.all_regimes:
        result = run_all_regimes(
            args.panel_size, args.repetitions,
            condition=args.condition, output_tag=args.output_tag,
        )
    else:
        features = list(DEMOGRAPHIC_ATTRIBUTES)
        regime = "demographic_quotas"
        if args.include_party:
            features.append("political_alignment")
            regime = "demographic_plus_party_quotas"
        if args.include_climate:
            features.append("climate_concern")
            regime = "all_observed_quotas" if args.include_party else "demographic_plus_concern_quotas"
        result = run(
            features, args.panel_size, args.repetitions, regime,
            condition=args.condition, output_tag=args.output_tag,
        )
    print(json.dumps(result, indent=2))
