"""Vault FRR with and without one retry, measured on CASIA-Thousand test (chosen algorithm).

The vault accepts only if left iris AND right iris AND palm vein match. CASIA-Thousand is captured
with a binocular camera, so left and right images with the same index come from the same capture
(one glance). That lets us measure the two eyes together, including any correlation between them
(a blurred capture usually hurts both eyes), instead of assuming they fail independently.

For every person and every enrolment index e:
    attempt k (k != e) succeeds if  d(L_e, L_k) < t  and  d(R_e, R_k) < t
    one retry: the user fails only if two different attempts k1 != k2 both fail (two: three attempts).
Palm vein is not measured here: it is combined with the assumed FNMR from configs (0.5 %).

Failures to acquire count as non-matches. Thresholds are fixed on the dev split.

Repeated for the per-eye FMR targets 3e-5 (design), 5e-5 (ceiling) and 1e-4, and for 0, 1, 2 retries.

Usage:
    python scripts/retry_analysis.py            # writes results/evaluation/retry.md
"""

import itertools
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from iris_vault.paths import CONFIGS, ROOT  # noqa: E402

PALM_FNMR = 0.0024  # measured: CompCode, PolyU NIR test, FMR 1e-4 (Palm_Vein/results/evaluation/retry.md)
VAULT_FRR_LIMIT = 0.05


def thresholds(algo: str, targets) -> dict:
    """Threshold fixed on dev (failures counted) for each per-eye FMR target."""
    from iris_vault.evaluation.metrics import ScoreSet
    z = np.load(ROOT / "results" / "scores" / algo / "casia_thousand_dev.npz", allow_pickle=False)
    s = ScoreSet.from_scores(z["score"], z["status"], z["genuine"], str(z["score_type"]), "counted")
    sign = 1.0 if str(z["score_type"]) == "distance" else -1.0
    return {t: sign * s.threshold_at_fmr(t) for t in targets}


def attempts(z, thr: float, sign: float):
    """Per person: {capture index: {other index: both eyes matched}} on the test split."""
    ids, gen = z["image_ids"], z["genuine"]
    i, j = z["i"][gen], z["j"][gen]
    match = (z["status"][gen] == 0) & (sign * z["score"][gen] < sign * thr)
    table = defaultdict(dict)
    for a, b, m in zip(i, j, match):
        _, person, eye, ia = ids[a].split("/")
        ib = ids[b].split("/")[-1]
        table[(person, eye)][(ia, ib)] = table[(person, eye)][(ib, ia)] = bool(m)
    per_eye, res = [], {0: [], 1: [], 2: []}
    for p in sorted({p for p, _ in table}):
        L, R = table.get((p, "left"), {}), table.get((p, "right"), {})
        per_eye += list(L.values()) + list(R.values())
        idx = sorted({a for a, _ in L} & {a for a, _ in R})
        for e in idx:
            att = [L.get((e, k), False) and R.get((e, k), False) for k in idx if k != e]
            res[0] += att
            res[1] += [x or y for x, y in itertools.permutations(att, 2)]
            res[2] += [x or y or w for x, y, w in itertools.permutations(att, 3)]
    return 1 - np.mean(per_eye), {k: 1 - np.mean(v) for k, v in res.items()}, len(res[0])


def main() -> None:
    cfg = yaml.safe_load(open(CONFIGS / "recognizer.yaml"))
    algo = cfg["algorithm"]
    sign = 1.0 if cfg["score_type"] == "distance" else -1.0
    z = np.load(ROOT / "results" / "scores" / algo / "casia_thousand_test.npz", allow_pickle=False)
    targets = [3e-5, 5e-5, 1e-4]
    vault = lambda iris: 1 - (1 - iris) * (1 - PALM_FNMR)  # noqa: E731
    out = ["# Vault FRR with retries (CASIA-Thousand test)", "",
           f"Algorithm {algo}. Threshold fixed on dev for each per-eye FMR target, failures counted.",
           "Both eyes from the same capture (binocular camera), so their correlation is included.",
           f"Palm vein: measured FNMR {100 * PALM_FNMR:.2f} % (CompCode, PolyU NIR test), kept constant over retries. Vault FRR limit {100 * VAULT_FRR_LIMIT:.0f} %.", "",
           "| Per-eye FMR | Vault FAR (N=4, palm 1e-4) | FNMR per eye | Both eyes, 1 attempt | Vault FRR, no retry | 1 retry | 2 retries |",
           "|---|---|---|---|---|---|---|"]
    for t, thr in thresholds(algo, targets).items():
        eye, iris, n = attempts(z, thr, sign)
        far = 4 * t * t * 1e-4
        cells = [f"{t:.0e}", f"{far:.1e} / {2 * far:.1e} / {3 * far:.1e}", f"{100 * eye:.2f} %", f"{100 * iris[0]:.2f} %"]
        cells += [f"{100 * vault(iris[k]):.2f} %" + (" ok" if vault(iris[k]) <= VAULT_FRR_LIMIT else "") for k in (0, 1, 2)]
        out.append("| " + " | ".join(cells) + " |")
    out += ["", "Vault FAR column: no retry / 1 retry / 2 retries (each retry gives an impostor one more chance).",
            "If attempts were independent, one retry would square the failure rate; the measured gain is much",
            "smaller because failures concentrate on some eyes and captures (they fail again on the retry)."]
    path = ROOT / "results" / "evaluation" / "retry.md"
    path.write_text("\n".join(out) + "\n")
    print("\n".join(out))
    print(f"\n[OK] {path}")


if __name__ == "__main__":
    main()
