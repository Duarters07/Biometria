"""Export score files to CSV, e.g. for the MATLAB scripts of the practical classes.

One CSV per algorithm x dataset x split in results/evaluation/csv/ (git-ignored):

    image_a, image_b, genuine (1/0), score, status (ok | fta | compare_failed), score_type

Large files (CASIA-Thousand has 2.5 million impostor pairs per split) can be reduced with
--max-impostors: all genuine pairs are kept and impostor pairs are sampled with a fixed seed.

Usage (from work/Algorithms/Iris/):
    python scripts/export_scores_csv.py
    python scripts/export_scores_csv.py --algorithm open_iris --dataset mmu1
    python scripts/export_scores_csv.py --max-impostors 100000
"""

import argparse

import numpy as np
import pandas as pd

from iris_vault.paths import RESULTS

STATUS = {0: "ok", 1: "fta", 2: "compare_failed"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--algorithm")
    ap.add_argument("--dataset")
    ap.add_argument("--max-impostors", type=int, default=0, help="sample impostor pairs (0 = all)")
    args = ap.parse_args()

    out_dir = RESULTS / "evaluation" / "csv"
    out_dir.mkdir(parents=True, exist_ok=True)
    for path in sorted((RESULTS / "scores").glob("*/*.npz")):
        z = np.load(path, allow_pickle=False)
        if (args.algorithm and str(z["algorithm"]) != args.algorithm) or (args.dataset and str(z["dataset"]) != args.dataset):
            continue
        keep = np.arange(len(z["score"]))
        imp = np.flatnonzero(~z["genuine"])
        if args.max_impostors and len(imp) > args.max_impostors:
            sampled = np.random.default_rng(0).choice(imp, args.max_impostors, replace=False)
            keep = np.sort(np.concatenate([np.flatnonzero(z["genuine"]), sampled]))
        ids = z["image_ids"]
        df = pd.DataFrame({
            "image_a": ids[z["i"][keep]], "image_b": ids[z["j"][keep]],
            "genuine": z["genuine"][keep].astype(int), "score": z["score"][keep],
            "status": [STATUS[s] for s in z["status"][keep]], "score_type": str(z["score_type"]),
        })
        name = f"{z['algorithm']}_{z['dataset']}_{z['split']}.csv"
        df.to_csv(out_dir / name, index=False)
        print(f"{name}: {len(df):,} rows")


if __name__ == "__main__":
    main()
