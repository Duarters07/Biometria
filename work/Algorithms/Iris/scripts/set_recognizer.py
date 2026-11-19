"""Phase 7: write configs/recognizer.yaml from the evaluation (algorithm + calibrated threshold).

Takes the algorithm ranked first by the choice criteria (results/evaluation/selection.md), or
the one given with --algorithm, and its threshold fixed on CASIA-Thousand dev at FMR 3e-5.
Run `python scripts/evaluate.py` first. Commit configs/recognizer.yaml afterwards: it is what
IrisRecognizer() loads.

Usage (from work/Algorithms/Iris/):
    python scripts/set_recognizer.py                 # the chosen algorithm
    python scripts/set_recognizer.py --algorithm hdbif
"""

import argparse
import datetime
import sys

import pandas as pd

from iris_vault.evaluation.report import VAULT_FMR, VAULT_FNMR_LIMIT, ranking
from iris_vault.paths import CONFIGS, RESULTS

HEADER = """# The iris algorithm chosen for the vault, ready to use through iris_vault.IrisRecognizer.
# Written by scripts/set_recognizer.py from the evaluation (do not edit by hand).
#
# threshold is in the algorithm's own score scale: with score_type "distance" a pair is accepted
# when score < threshold; with "similarity" when score > threshold.

"""


def build_config(op: pd.DataFrame, comparison: pd.DataFrame, algorithm=None) -> str:
    ranked = ranking(op, comparison)
    if ranked.empty:
        raise SystemExit("No CASIA-Thousand dev/test results. Run Phase 4 and then scripts/evaluate.py.")
    if algorithm:
        ranked = ranked[ranked["algorithm"] == algorithm]
        if ranked.empty:
            raise SystemExit(f"No CASIA-Thousand results for {algorithm}.")
    r = ranked.iloc[0]
    # operating_point.csv stores thresholds as distances (similarity scores are negated)
    threshold = float(r["threshold"]) if r["score_type"] == "distance" else -float(r["threshold"])
    lines = [
        f"algorithm: {r['algorithm']}",
        f"score_type: {r['score_type']}",
        f"threshold: {threshold!r}",
        "status: calibrated",
        "calibration:",
        "  dataset: casia_thousand",
        f"  threshold_from: {r['threshold_from']}",
        f"  target_fmr: {VAULT_FMR}",
        f"  test_fmr_percent: {r['fmr_%']}",
        f"  test_fnmr_percent: {r['fnmr_%']}",
        f"  vault_fnmr_limit_percent: {VAULT_FNMR_LIMIT * 100:.2f}",
        f"  meets_vault_limit: {str(bool(r['meets_1.80%'])).lower()}",
        f"  chosen_by: {'criteria (first in ranking)' if algorithm is None else 'explicit --algorithm'}",
        f"  date: {datetime.date.today().isoformat()}",
    ]
    return HEADER + "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--algorithm", help="use this algorithm instead of the one ranked first")
    args = ap.parse_args()
    ev = RESULTS / "evaluation"
    if not (ev / "operating_point.csv").exists():
        sys.exit("Run python scripts/evaluate.py first.")
    text = build_config(pd.read_csv(ev / "operating_point.csv"), pd.read_csv(ev / "comparison.csv"), args.algorithm)
    (CONFIGS / "recognizer.yaml").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
