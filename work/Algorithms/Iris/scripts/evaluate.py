"""Phases 5-6: statistics, plots, validation against the paper, and choice of the algorithm.

Uses every score file produced so far by Phase 4, so it can be run on partial results (e.g. only
MMU1). Validation and choice need CASIA-Thousand dev/test; until then they say "not available".

Outputs in results/evaluation/ (git-ignored): comparison.csv/.md, operating_point.csv,
validation.md, selection.md, figures/det_*.png, figures/scores_*.png

Usage (from work/Algorithms/Iris/):
    python scripts/evaluate.py                     # 95 % CIs with 100 bootstrap resamples of persons
    python scripts/evaluate.py --bootstrap 0       # no CIs (fast)
    python scripts/evaluate.py --dataset mmu1
"""

import argparse

from iris_vault.evaluation.report import evaluate


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bootstrap", type=int, default=100, help="resamples for the confidence intervals (0 = none)")
    ap.add_argument("--dataset", action="append", help="limit to these datasets (repeatable)")
    args = ap.parse_args()

    out = evaluate(reps=args.bootstrap, datasets=args.dataset)
    for name in ("comparison", "validation", "selection"):
        print(out[name].read_text())
    print(f"Figures in {out['comparison'].parent / 'figures'}")


if __name__ == "__main__":
    main()
