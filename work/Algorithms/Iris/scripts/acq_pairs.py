"""Paired scores from our own IriShield acquisition (4 group members), as on the board in class.

Per eye, N persons with M images each give (Module 5 notes, p.18-19):
    genuine   N * M(M-1)/2          (4 x 10 = 40 with N = 4, M = 5)
    impostor  M^2 * N(N-1)/2        (25 x 6 = 150)
For the JOINT left/right distribution (Module 7, s21-23) a presentation is (left_k, right_k) of
one person: the pair of attempts k and m of persons a and b gives one point (d_L, d_R).
Glasses are left out (a separate condition); P14 wears clear contact lenses (kept).

Usage (from work/Algorithms/Iris/):
    python scripts/acq_pairs.py --images ../../../iris_acquisition
Writes work/Measurements/iris_irishield/acq_pairs.npz and acq_pairs.md (scores only, no images).
"""

import argparse
import itertools
import re
from pathlib import Path

import cv2
import numpy as np

from iris_vault.recognizer import IrisRecognizer

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "work" / "Measurements" / "iris_irishield"
NAME = re.compile(r"iris_(P\d+)_(s\d+)_([a-z0-9-]+)_([LR])_(\d+)\.bmp$", re.I)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", type=Path, required=True)
    a = ap.parse_args()
    rec = IrisRecognizer()
    tpl = {}
    for f in sorted(a.images.glob("*.bmp")):
        m = NAME.search(f.name)
        if not m or m.group(3) == "glasses":
            continue
        p, _, _, side, k = m.groups()
        tpl[(p, side, int(k))] = rec.enroll(cv2.imread(str(f), cv2.IMREAD_GRAYSCALE), "left" if side == "L" else "right")

    lines = ["# IriShield paired scores (4 group members, glasses excluded)", "",
             "| Eye | Persons | Images | Genuine pairs | Impostor pairs | Formula N M(M-1)/2 and M^2 N(N-1)/2 with M = 5 |",
             "|---|---|---|---|---|---|"]
    out = {}
    for side in ("L", "R"):
        keys = sorted(k for k in tpl if k[1] == side)
        g, i = [], []
        for x, y in itertools.combinations(keys, 2):
            (g if x[0] == y[0] else i).append(rec.compare(tpl[x], tpl[y]))
        out[f"gen_{side}"], out[f"imp_{side}"] = np.array(g), np.array(i)
        n = len({k[0] for k in keys})
        lines.append(f"| {side} | {n} | {len(keys)} | {len(g)} | {len(i)} | {n * 10} and {25 * n * (n - 1) // 2} |")
    pres = sorted({(p, k) for p, s, k in tpl if (p, "L", k) in tpl and (p, "R", k) in tpl})
    jg, ji = [], []
    for (pa, ka), (pb, kb) in itertools.combinations(pres, 2):
        pt = (rec.compare(tpl[(pa, "L", ka)], tpl[(pb, "L", kb)]), rec.compare(tpl[(pa, "R", ka)], tpl[(pb, "R", kb)]))
        (jg if pa == pb else ji).append(pt)
    out["joint_gen"], out["joint_imp"] = np.array(jg), np.array(ji)
    rho_g = np.corrcoef(out["joint_gen"].T)[0, 1]
    rho_i = np.corrcoef(out["joint_imp"].T)[0, 1]
    thr = rec.threshold
    lines += ["", f"Joint (left, right) presentations: {len(pres)}; genuine pairs {len(jg)}, impostor pairs {len(ji)}; "
              f"rho genuine {rho_g:.2f}, impostor {rho_i:.2f}.",
              f"AND at {thr:.3f} per eye: genuine rejected {np.mean((out['joint_gen'] >= thr).any(1)) * 100:.1f} %, "
              f"impostors accepted {int((out['joint_imp'] < thr).all(1).sum())} of {len(ji)}.",
              "", "Too few pairs for statistics (rule of three: 0 of 150 impostors only bounds the FMR below 2 %): "
              "these numbers show that the sensor and the pipeline work; the statistics come from CASIA-Thousand."]
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(OUT / "acq_pairs.npz", threshold=thr, **out)
    (OUT / "acq_pairs.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
