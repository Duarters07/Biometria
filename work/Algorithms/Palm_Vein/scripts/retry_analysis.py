"""Suite and vault FRR with retries, measured on the main test split (chosen algorithm).

The suite uses palm vein alone, so its FRR is the palm FNMR at the suite threshold, plus what a
retry recovers. For every hand and every enrolment image e:
    attempt k (k != e) succeeds if score(e, k) passes the threshold
    one retry: the user fails only if two different attempts k1 != k2 both fail (two: three attempts)
Failures concentrate on some hands, so this is measured, not assumed independent.

Thresholds: the calibrated ones in configs/recognizer.yaml (fixed on dev). Each retry also gives
an impostor one more chance (FAR x2, x3).

The vault line is the palm FNMR at FMR 1e-4: the value to put in the iris retry analysis
(work/Algorithms/Iris/scripts/retry_analysis.py, PALM_FNMR) instead of the assumed 0.5 %.

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/retry_analysis.py            # writes results/evaluation/retry.md
"""

import itertools
from collections import defaultdict

import numpy as np
import yaml

from palm_vault.evaluation.report import MAIN, OPERATING
from palm_vault.paths import CONFIGS, RESULTS


def attempts(z, thr: float, sign: float):
    """FNMR with 0, 1 and 2 retries on the genuine pairs of a score file."""
    ids, gen = z["image_ids"], z["genuine"]
    i, j = z["i"][gen], z["j"][gen]
    ok = (z["status"][gen] == 0) & (sign * z["score"][gen] < sign * thr)
    table = defaultdict(dict)
    for a, b, m in zip(i, j, ok):
        cls = ids[a].rsplit("/", 1)[0]
        ia, ib = ids[a].rsplit("/", 1)[1], ids[b].rsplit("/", 1)[1]
        table[cls][(ia, ib)] = table[cls][(ib, ia)] = bool(m)
    res = {0: [], 1: [], 2: []}
    for pairs in table.values():
        idx = sorted({a for a, _ in pairs})
        for e in idx:
            # only the attempts that form a genuine pair in the protocol (cross-session on PolyU)
            att = [pairs[(e, k)] for k in idx if k != e and (e, k) in pairs]
            res[0] += att
            res[1] += [x or y for x, y in itertools.permutations(att, 2)]
            res[2] += [x or y or w for x, y, w in itertools.permutations(att, 3)]
    return {k: 1 - float(np.mean(v)) for k, v in res.items()}, len(table)


def main() -> None:
    cfg = yaml.safe_load(open(CONFIGS / "recognizer.yaml"))
    if cfg.get("status") != "calibrated":
        raise SystemExit("configs/recognizer.yaml is not calibrated yet: run scripts/evaluate.py and scripts/set_recognizer.py.")
    algo = cfg["algorithm"]
    # recognizer.yaml stores thresholds in the score scale; work in distances (similarity negated)
    sign = 1.0 if cfg["score_type"] == "distance" else -1.0
    z = np.load(RESULTS / "scores" / algo / f"{MAIN[0]}_{MAIN[1]}.npz", allow_pickle=False)

    out = [f"# Suite and vault FRR with retries ({MAIN[0]} {MAIN[1]})", "",
           f"Algorithm {algo}, thresholds from configs/recognizer.yaml (fixed on dev), failures counted.", "",
           "| Zone | Target FMR | FAR (no retry / 1 / 2) | FNMR, no retry | 1 retry | 2 retries | Limit |",
           "|---|---|---|---|---|---|---|"]
    for zone in ("suite", "vault"):
        thr = float(cfg["thresholds"][zone])
        frr, hands = attempts(z, thr, sign)
        fmr, limit = OPERATING[zone]["fmr"], OPERATING[zone]["fnmr_limit"]
        far = fmr * (12 if zone == "suite" else 1)
        far_txt = f"{far:.1e} / {2 * far:.1e} / {3 * far:.1e}" if zone == "suite" else "(fused with both irises)"
        cells = [zone, f"{fmr:.2g}", far_txt] + [f"{100 * frr[k]:.2f} %" + (" ok" if frr[k] <= limit else "") for k in (0, 1, 2)]
        out.append("| " + " | ".join(cells + [f"{100 * limit:.1f} %"]) + " |")
    out += ["", f"{hands} hands in the test split. Suite FAR = 12 x FMR per attempt (1:N over 12 members).",
            "Vault: the palm FNMR without retry is the value for PALM_FNMR in the iris retry analysis."]
    path = RESULTS / "evaluation" / "retry.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\n[OK] {path}")


if __name__ == "__main__":
    main()
