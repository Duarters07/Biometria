"""Suite margin table: CompCode with and without the +-15 deg rotation search on PolyU NIR.

For each matching mode and each retry policy (0 or 1 retry), the threshold is fixed on dev so that
12 x attempts x FMR <= 1e-4, then FMR and FNMR (with the per-hand retry model) are read on test.
Usage (from work/Algorithms/Palm_Vein/):
    PYTHONPATH=src:scripts .venv/bin/python scripts/suite_margin.py
Prints the table copied to work/Measurements/suite_margin/suite_margin.md (Report 3, operating policy).
"""
import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import numpy as np
import pandas as pd

import calibrate_rotation as cr
import retry_analysis as ra
from palm_vault.algorithms.registry import get_algorithm
from palm_vault.paths import RESULTS


def as_z(split, scoreset_scores):
    pairs = np.load(RESULTS / "pairs" / f"polyu_nir_{split}.npz")
    stored = np.load(RESULTS / "scores" / "compcode" / f"polyu_nir_{split}.npz")
    z = {k: stored[k] for k in stored.files}
    z["score"] = scoreset_scores
    return z


def main():
    algo = get_algorithm("compcode")
    manifest = pd.read_csv(RESULTS / "manifests" / "polyu_nir.csv", dtype=str,
                           keep_default_na=False).set_index("image_id")
    out = {}
    for split in ("dev", "test"):
        pairs = np.load(RESULTS / "pairs" / f"polyu_nir_{split}.npz")
        stored = np.load(RESULTS / "scores" / "compcode" / f"polyu_nir_{split}.npz")
        paths = manifest.loc[pairs["image_ids"], "path"].to_numpy()
        bits = cr.templates(algo, paths)
        i, j = pairs["i"], pairs["j"]
        drot = np.full(len(i), np.inf, dtype=np.float32)
        d0 = None
        for a in range(len(cr.ANGLES)):
            d = cr.min_distance(bits[0], bits[a], algo.shift)[i, j]
            if a == 0:
                d0 = d.copy()
            np.minimum(drot, d, out=drot)
        out[split] = (stored, d0, drot)
        print(split, "done", flush=True)

    rows = []
    for mode, idx in (("one alignment", 1), ("rotation search", 2)):
        dev_st, test_st = out["dev"][0], out["test"][0]
        dv, tv = out["dev"][idx], out["test"][idx]
        okd = dev_st["status"] == 0
        imp_dev = np.sort(dv[okd & ~dev_st["genuine"].astype(bool)])
        for retries in (0, 1, 2):
            target = 1e-4 / 12 / (retries + 1)
            k = int(np.floor(target * len(imp_dev)))
            thr = float(imp_dev[k]) if k > 0 else float(imp_dev[0]) - 1e-9
            # strict "<" accept; threshold = k-th smallest -> at most k impostors below
            g = test_st["genuine"].astype(bool)
            okt = test_st["status"] == 0
            imp_t = tv[okt & ~g]
            fmr = float(np.mean(imp_t < thr))
            z = {kk: test_st[kk] for kk in test_st.files}
            z["score"] = tv
            res = ra.attempts(z, thr, 1.0)[0]; res = " / ".join(f"{100*res[q]:.2f} %" for q in (0, 1, 2))
            rows.append((mode, retries, thr, fmr, 12 * (retries + 1) * fmr, res))
            print(mode, retries, f"thr {thr:.4f} fmr {fmr:.2e} FAR {12*(retries+1)*fmr:.2e}", res, flush=True)
    print("\n| Matching | Retries | Threshold (dev) | FMR test | Suite FAR | FNMR 0 / 1 / 2 retries |")
    print("|---|---|---|---|---|---|")
    for mode, r, thr, fmr, far, res in rows:
        print(f"| {mode} | {r} | {thr:.4f} | {fmr:.1e} | {far:.1e} | {res} |")


if __name__ == "__main__":
    main()
