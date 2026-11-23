"""Phases 5-6: statistics, plots and choice of the algorithm.

Uses every score file produced so far by Phase 4, so it can be run on partial results (e.g. only
one algorithm). The choice needs the polyu_nir dev/test splits; until then it says "not available".

Outputs in results/evaluation/ (git-ignored): comparison.csv/.md, operating_point.csv,
selection.md, figures/det_*.png, figures/scores_*.png

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/evaluate.py                     # 95 % CIs with 100 bootstrap resamples of persons
    python scripts/evaluate.py --bootstrap 0       # no CIs (fast)
    python scripts/evaluate.py --dataset mmu_palm
"""

import argparse

from palm_vault.evaluation.report import evaluate


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bootstrap", type=int, default=100, help="resamples for the confidence intervals (0 = none)")
    ap.add_argument("--dataset", action="append", help="limit to these datasets (repeatable)")
    args = ap.parse_args()

    out = evaluate(reps=args.bootstrap, datasets=args.dataset)
    for name in ("comparison", "selection"):
        print(out[name].read_text())
    print(f"Figures in {out['comparison'].parent / 'figures'}")


if __name__ == "__main__":
    main()
