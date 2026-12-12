"""Thresholds for CompCode with a rotation search, calibrated on PolyU NIR (step A2 of Report 3).

On RD920 frames the probe ROI is also cut at +-5, 10, 15 degrees and the best distance is kept
(scripts/rd920_eval.py --rotation-search). This gives every impostor 7 chances instead of 1, so
the thresholds of configs/recognizer.yaml (one alignment) would let in more impostors than
planned. This script repeats the same search on PolyU NIR and fixes new thresholds on dev:

    1. every dev/test image -> CompCode template at 0 degrees and at each search angle
       (PolyU images are already 128 x 128 ROIs: they are rotated around their centre, borders
       reflected; on the RD920 the ROI is re-cut from the full frame instead)
    2. distance of a pair = min over angles of the second image and over the 9 x 9 shifts of
       CompCode, the same rule as rd920_eval.py
    3. thresholds at suite FMR 8.33e-6 and vault FMR 1e-4 on dev, FNMR and FMR checked on test

The distances are computed as matrix products of the bit codes (Hamming = |a| + |b| - 2 a.b),
which gives the same values as CompetitiveCode.compare and is fast enough for 4.5 M pairs.
Step 1 of the check: the 0-degree distances must equal results/scores/compcode/polyu_nir_*.npz.

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/calibrate_rotation.py
Writes configs/rotation_search.yaml, read by rd920_eval.py --rotation-search.
"""

import time

import cv2
import numpy as np
import pandas as pd
import yaml

from palm_vault.algorithms.base import load_gray
from palm_vault.algorithms.registry import get_algorithm
from palm_vault.evaluation.metrics import ScoreSet
from palm_vault.paths import CONFIGS, RESULTS, ROOT

ANGLES = (0, -15, -10, -5, 5, 10, 15)    # same search as rd920_eval.py (0 = no rotation)
TARGETS = {"suite": 8.33e-6, "vault": 1e-4}


def templates(algo, paths):
    """bits[a, n, h, w, 3] for every angle a and image n."""
    out = []
    for p in paths:
        img = load_gray(ROOT / "data" / p)
        h, w = img.shape
        row = []
        for ang in ANGLES:
            if ang:
                rot = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
                img_a = cv2.warpAffine(img, rot, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            else:
                img_a = img
            row.append(algo.extract(img_a, "unknown")["bits"])
        out.append(row)
    return np.asarray(out, dtype=np.float32).transpose(1, 0, 2, 3, 4)


def min_distance(b1, b2, shift):
    """Matrix of CompCode distances between all b1 (rows) and b2 (columns), min over shifts."""
    n, h, w, _ = b1.shape
    best = np.full((n, n), np.inf, dtype=np.float32)
    for dy in range(-shift, shift + 1):
        r1, r2 = slice(max(0, dy), h + min(0, dy)), slice(max(0, -dy), h + min(0, -dy))
        for dx in range(-shift, shift + 1):
            c1, c2 = slice(max(0, dx), w + min(0, dx)), slice(max(0, -dx), w + min(0, -dx))
            a = b1[:, r1, c1].reshape(n, -1)
            b = b2[:, r2, c2].reshape(n, -1)
            ham = a.sum(1)[:, None] + b.sum(1)[None, :] - 2.0 * (a @ b.T)
            np.minimum(best, ham / a.shape[1], out=best)
    return best


def run_split(algo, manifest, split):
    pairs = np.load(RESULTS / "pairs" / f"polyu_nir_{split}.npz")
    stored = np.load(RESULTS / "scores" / "compcode" / f"polyu_nir_{split}.npz")
    paths = manifest.loc[pairs["image_ids"], "path"].to_numpy()
    t0 = time.time()
    bits = templates(algo, paths)
    i, j, gen = pairs["i"], pairs["j"], pairs["genuine"]
    d0 = None
    drot = np.full(len(i), np.inf, dtype=np.float32)
    for a in range(len(ANGLES)):
        m = min_distance(bits[0], bits[a], algo.shift)
        d = m[i, j]
        if a == 0:
            d0 = d.copy()
        np.minimum(drot, d, out=drot)
    ok = stored["status"] == 0
    err = float(np.max(np.abs(d0[ok] - stored["score"][ok])))
    print(f"{split}: {len(paths)} images, {len(i)} pairs, {time.time() - t0:.0f} s, "
          f"max difference to the stored scores {err:.2e}")
    status = stored["status"]
    return (ScoreSet.from_scores(d0, status, gen, "distance", "ignored"),
            ScoreSet.from_scores(drot, status, gen, "distance", "ignored"), err)


def main() -> None:
    algo = get_algorithm("compcode")
    manifest = pd.read_csv(RESULTS / "manifests" / "polyu_nir.csv", dtype=str,
                           keep_default_na=False).set_index("image_id")
    dev0, devr, e1 = run_split(algo, manifest, "dev")
    test0, testr, e2 = run_split(algo, manifest, "test")
    cfg = yaml.safe_load(open(CONFIGS / "recognizer.yaml"))

    rows, thr = [], {}
    for zone, target in TARGETS.items():
        t0, tr = dev0.threshold_at_fmr(target), devr.threshold_at_fmr(target)
        thr[zone] = tr
        for name, t, s in (("one alignment", t0, test0), ("rotation search", tr, testr)):
            rows.append(f"| {zone} | {name} | {t:.4f} | {100 * s.fmr(t):.5f} % | {100 * s.fnmr(t):.3f} % |")
        print(f"{zone}: threshold {t0:.4f} -> {tr:.4f} (recognizer.yaml {cfg['thresholds'][zone]:.4f})")

    out = {
        "algorithm": "compcode",
        "angles_deg": list(ANGLES[1:]),
        "thresholds": {z: float(v) for z, v in thr.items()},
        "calibration": {"dataset": "polyu_nir", "threshold_from": "dev",
                        "targets_fmr": TARGETS, "check_max_score_difference": max(e1, e2),
                        "date": time.strftime("%Y-%m-%d")},
    }
    header = ("# CompCode thresholds when the probe is also compared at +-5, 10, 15 degrees (min distance).\n"
              "# Written by scripts/calibrate_rotation.py (do not edit by hand). Used by rd920_eval.py --rotation-search.\n")
    (CONFIGS / "rotation_search.yaml").write_text(header + yaml.safe_dump(out, sort_keys=False))
    print("\n| Zone | Matching | Threshold (dev) | FMR test | FNMR test |\n|---|---|---|---|---|")
    print("\n".join(rows))
    print(f"\n[OK] {CONFIGS / 'rotation_search.yaml'}")


if __name__ == "__main__":
    main()
