"""Phase 2: read every dataset and write its manifest (one row per usable image).

Outputs (git-ignored):
    results/manifests/<dataset>.csv           usable images: subject, hand, class, size, ...
    results/manifests/<dataset>_dropped.csv   files not used, with the reason
    results/manifests/summary.csv             one line per dataset

Exit code 1 if any dataset fails its checks (counts vs configs/datasets.yaml, ids, labels).

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/build_manifest.py              # all datasets
    python scripts/build_manifest.py --only mmu_palm
"""

import argparse
import sys

import pandas as pd

from palm_vault.datasets.manifest import build_manifest, dropped_reasons, load_config, summary
from palm_vault.paths import RESULTS


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="dataset key from configs/datasets.yaml")
    args = ap.parse_args()

    keys = [args.only] if args.only else list(load_config()["datasets"])
    out = RESULTS / "manifests"
    out.mkdir(parents=True, exist_ok=True)

    rows, all_ok = [], True
    for key in keys:
        r = build_manifest(key)
        r.images.to_csv(out / f"{key}.csv", index=False)
        r.dropped.to_csv(out / f"{key}_dropped.csv", index=False)
        s = summary(r)
        rows.append(s)
        all_ok &= r.ok

        print(f"\n[{'OK' if r.ok else 'FAIL'}] {key}")
        for k, v in s.items():
            if k != "dataset":
                print(f"    {k:<32} {v}")
        for line in dropped_reasons(r):
            print(f"    dropped: {line}")
        for check, passed in r.checks.items():
            if not passed:
                print(f"    check failed: {check}")

    if not args.only:
        pd.DataFrame(rows).to_csv(out / "summary.csv", index=False)
    print(f"\nManifests written to {out}")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
