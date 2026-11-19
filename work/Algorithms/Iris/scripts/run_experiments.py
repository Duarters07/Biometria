"""Phase 4: extract templates and score all pairs, for every algorithm x dataset.

Each step writes its results to disk and skips what is already done, so the command can be
interrupted and run again. Each algorithm runs in its own Python process (the CVRL methods
cannot share one).

Outputs (git-ignored):
    cache/templates/<algorithm>/<dataset>/            templates
    results/extraction/<algorithm>_<dataset>.csv      per image: ok / fta + reason + time
    results/scores/<algorithm>/<dataset>_<split>.npz  per pair: score + status
    results/scores/<algorithm>/<dataset>_<split>_suspicious.csv  impostor pairs that look genuine
    results/scores/phase4_summary.csv                 one line per algorithm x dataset x split

Usage (from work/Algorithms/Iris/):
    python scripts/run_experiments.py                                  # everything in configs/experiments.yaml
    python scripts/run_experiments.py --algorithm open_iris --dataset mmu1
    python scripts/run_experiments.py --algorithm hdbif --dataset casia_thousand --rescore
"""

import argparse
import json
import subprocess
import sys
import time

import numpy as np
import pandas as pd
import yaml

from iris_vault.paths import CONFIGS, RESULTS


def run_one(algorithm: str, dataset: str, workers: dict, rescore: bool) -> list:
    from iris_vault.scoring.compare import sanity, score_split, scores_path
    from iris_vault.scoring.extract import extract_dataset

    t0 = time.perf_counter()
    log = extract_dataset(algorithm, dataset, workers=workers["extract"])
    t_extract = time.perf_counter() - t0
    fta = log[log["status"] == "fta"]
    errors = fta[fta["reason"].str.startswith("error:")]
    secs = pd.to_numeric(log["seconds"], errors="coerce")

    manifest = pd.read_csv(RESULTS / "manifests" / f"{dataset}.csv", dtype=str, keep_default_na=False)
    splits = sorted(p.stem.split("_")[-1] for p in (RESULTS / "pairs").glob(f"{dataset}_*.npz"))
    rows = []
    for split in splits:
        path = scores_path(algorithm, dataset, split)
        t0 = time.perf_counter()
        if rescore or not path.exists():
            score_split(algorithm, dataset, split, workers=workers["score"])
        t_score = time.perf_counter() - t0
        s = sanity(path)
        idx = s.pop("_suspicious_idx")
        if len(idx):
            z = np.load(path, allow_pickle=False)
            ids = z["image_ids"]
            paths = manifest.set_index("image_id")["path"]
            pd.DataFrame({
                "image_a": ids[z["i"][idx]], "image_b": ids[z["j"][idx]], "score": z["score"][idx],
                "path_a": paths.loc[ids[z["i"][idx]]].to_numpy(), "path_b": paths.loc[ids[z["j"][idx]]].to_numpy(),
            }).sort_values("score").to_csv(path.with_name(path.stem + "_suspicious.csv"), index=False)
        rows.append({
            "algorithm": algorithm, "dataset": dataset, "split": split,
            "images": len(log), "fta images": len(fta), "fta %": round(100 * len(fta) / max(len(log), 1), 2),
            "unexpected errors": len(errors),
            "extract s/img": round(float(secs.mean()), 3) if secs.notna().any() else "",
            "extract min": round(t_extract / 60, 1), "score min": round(t_score / 60, 1),
            **s,
        })
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--algorithm")
    ap.add_argument("--dataset")
    ap.add_argument("--rescore", action="store_true", help="score again even if the score file exists")
    ap.add_argument("--json", action="store_true", help=argparse.SUPPRESS)  # internal: child process output
    args = ap.parse_args()

    exp = yaml.safe_load(open(CONFIGS / "experiments.yaml"))
    algorithms = [args.algorithm] if args.algorithm else exp["algorithms"]
    datasets = [args.dataset] if args.dataset else exp["datasets"]

    if len(algorithms) == 1:
        rows = []
        for d in datasets:
            rows += run_one(algorithms[0], d, exp["workers"], args.rescore)
        if args.json:
            print("JSON:" + json.dumps(rows, default=str))
            return
    else:
        rows = []
        for a in algorithms:  # one process per algorithm
            cmd = [sys.executable, __file__, "--algorithm", a, "--json"]
            cmd += ["--dataset", args.dataset] if args.dataset else []
            cmd += ["--rescore"] if args.rescore else []
            proc = subprocess.run(cmd, stdout=subprocess.PIPE, text=True)
            out = [l for l in proc.stdout.splitlines() if l.startswith("JSON:")]
            if proc.returncode or not out:
                sys.exit(f"{a} failed (exit {proc.returncode})")
            rows += json.loads(out[-1][5:])

    df = pd.DataFrame(rows)
    summary = RESULTS / "scores" / "phase4_summary.csv"
    if summary.exists():
        old = pd.read_csv(summary)
        keys = set(zip(df["algorithm"], df["dataset"], df["split"]))
        old = old[[k not in keys for k in zip(old["algorithm"], old["dataset"], old["split"])]]
        df = pd.concat([old, df], ignore_index=True)
    df = df.sort_values(["dataset", "split", "algorithm"])
    df.to_csv(summary, index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(df.to_string(index=False))
    bad = df[~df["separated"].astype(bool) | (df["unexpected errors"].astype(int) > 0)]
    sys.exit(1 if len(bad) else 0)


if __name__ == "__main__":
    main()
