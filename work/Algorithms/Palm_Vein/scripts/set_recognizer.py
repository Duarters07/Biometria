"""Phase 7: write configs/recognizer.yaml from the evaluation (algorithm + calibrated thresholds).

Takes the algorithm ranked first by the choice criteria (results/evaluation/selection.md), or
the one given with --algorithm, and its two thresholds fixed on the dev split: suite (FMR 8.3e-6)
and vault (FMR 1e-4). Run `python scripts/evaluate.py` first. Commit configs/recognizer.yaml
afterwards: it is what PalmRecognizer() loads.

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/set_recognizer.py                 # the chosen algorithm
    python scripts/set_recognizer.py --algorithm lbp
"""

import argparse
import datetime
import sys

import pandas as pd

from palm_vault.evaluation.report import MAIN, OPERATING, ranking
from palm_vault.paths import CONFIGS, RESULTS

HEADER = """# The palm vein algorithm chosen for the suite and the vault, ready to use through
# palm_vault.PalmRecognizer. Written by scripts/set_recognizer.py from the evaluation (do not edit by hand).
#
# thresholds are in the algorithm's own score scale: with score_type "distance" a pair is accepted
# when score < threshold; with "similarity" when score > threshold.

"""


def build_config(op: pd.DataFrame, comparison: pd.DataFrame, algorithm=None) -> str:
    ranked = ranking(op, comparison)
    if ranked.empty:
        raise SystemExit(f"No {MAIN[0]} dev/test results. Run Phase 4 and then scripts/evaluate.py.")
    if algorithm:
        ranked = ranked[ranked["algorithm"] == algorithm]
        if ranked.empty:
            raise SystemExit(f"No {MAIN[0]} results for {algorithm}.")
    r = ranked.iloc[0]
    # operating_point.csv stores thresholds as distances (similarity scores are negated)
    conv = (lambda t: float(t)) if r["score_type"] == "distance" else (lambda t: -float(t))
    lines = [
        f"algorithm: {r['algorithm']}",
        f"score_type: {r['score_type']}",
        f"thresholds: {{suite: {conv(r['threshold'])!r}, vault: {conv(r['vault_threshold'])!r}}}",
        "status: calibrated",
        "calibration:",
        f"  dataset: {MAIN[0]}",
        "  threshold_from: dev",
        f"  suite: {{target_fmr: {OPERATING['suite']['fmr']:.3g}, test_fmr_percent: {r['fmr_%']}, test_fnmr_percent: {r['fnmr_%']}, "
        f"fnmr_limit_percent: {100 * OPERATING['suite']['fnmr_limit']:.1f}, meets_limit: {str(bool(r['meets_limit'])).lower()}}}",
        f"  vault: {{target_fmr: {OPERATING['vault']['fmr']:.3g}, test_fmr_percent: {r['vault_fmr_%']}, test_fnmr_percent: {r['vault_fnmr_%']}, "
        f"fnmr_assumed_percent: {100 * OPERATING['vault']['fnmr_limit']:.1f}, meets_assumption: {str(bool(r['vault_meets_0.5%'])).lower()}}}",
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
