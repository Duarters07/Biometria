"""Evaluate cancelable ArcIris templates (ISO/IEC 24745 properties) on a public iris dataset.

Needs the ArcIris embeddings of the dataset already extracted (scripts/run_experiments.py, or
extract_dataset("arciris", dataset)). Same four measurements as the palm vein evaluation
(work/Algorithms/Palm_Vein/docs/05_Template_Protection.md):

    1. accuracy retention: EER, FNMR at FMR 1e-3 / 1e-4 / 3e-5, d' (same pairs for every scheme);
    2. revocability: template stored with the old key, probe transformed with the new key;
    3. unlinkability: same eye in the suite and the vault database vs two different eyes (D_sys);
    4. stolen key + template: the attacker reconstructs the embedding (protection.reconstruct) and
       we count how often it is accepted against the victim's other captures.

    python scripts/protection_eval_iris.py --dataset gmbamu --impostors 300000

Output (git-ignored): results/protection/<dataset>/{summary.md, summary.json}.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from iris_vault import protection as P  # noqa: E402
from iris_vault.evaluation.metrics import ScoreSet  # noqa: E402
from iris_vault.protocol.pairs import Pairs  # noqa: E402

MASTER = {z: np.random.default_rng(20261208 + n).bytes(32) for n, z in enumerate(("suite", "vault"))}


def key(person: str, zone: str, version: int = 1) -> bytes:
    return P.derive_key(MASTER[zone], str(person), zone, b"eval", version)


def raw_distance(a, b):
    cos = (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1))
    return np.arccos(np.clip(cos, -1.0, 1.0))


def metrics(d, genuine):
    s = ScoreSet.from_scores(d, np.zeros(len(d), int), genuine, "distance", "counted")
    return {"n_genuine": s.n_genuine, "n_impostor": s.n_impostor, "eer_pct": 100 * s.eer(),
            "fnmr_at_fmr_1e-3_pct": 100 * s.fnmr_at_fmr(1e-3), "fnmr_at_fmr_1e-4_pct": 100 * s.fnmr_at_fmr(1e-4),
            "fnmr_at_fmr_3e-5_pct": 100 * s.fnmr_at_fmr(3e-5), "d_prime": s.decidability()}, s


def d_sys(mated, non, bins=40):
    """Global unlinkability measure (Gomez-Barrero et al. 2018); see the palm vein script."""
    edges = np.linspace(min(mated.min(), non.min()), max(mated.max(), non.max()) + 1e-12, bins + 1)
    pm, pn = np.histogram(mated, edges)[0] / len(mated), np.histogram(non, edges)[0] / len(non)
    with np.errstate(divide="ignore", invalid="ignore"):
        lr = np.where(pn > 0, pm / pn, np.where(pm > 0, np.inf, 1.0))
        dd = np.where(lr > 1, np.where(np.isinf(lr), 1.0, 2 * lr / (1 + lr) - 1), 0.0)
    return float((pm * dd).sum())


def d_sys_null(mated, non, rng, reps=20):
    pooled = np.concatenate([mated, non])
    return float(np.mean([d_sys(*np.split(rng.permutation(pooled), [len(mated)])) for _ in range(reps)]))


def by_class(idx_enrolled, cls):
    groups = {}
    for n, i in enumerate(idx_enrolled):
        groups.setdefault(cls[i], []).append(n)
    return groups


def verify_scores(X, cls, ii, jj, scheme, version_probe=1, version_enrolled=1):
    """Distance of every pair: enrolled image i stored under its key, probe j transformed with the
    key of the claimed identity (same key unless a revocation is simulated)."""
    if scheme == "raw":
        return raw_distance(X[ii], X[jj])
    out = np.empty(len(ii))
    for c, rows in by_class(ii, cls).items():
        rows = np.array(rows)
        k_old, k_new = key(c, "suite", version_enrolled), key(c, "suite", version_probe)
        stored = P.protect_many(X[ii[rows]], k_old, scheme)
        probe = P.protect_many(X[jj[rows]], k_new, scheme)
        out[rows] = P.distance(stored, probe, scheme)
    return out


def protect_images(X, cls, idx, zone, scheme):
    """Stored template of each image under the key of its own eye in `zone`."""
    out = [None] * len(idx)
    for c, rows in by_class(idx, cls).items():
        prot = P.protect_many(X[idx[rows]], key(c, zone), scheme)
        for r, v in zip(rows, prot):
            out[r] = v
    return np.stack(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="gmbamu")
    ap.add_argument("--split", default="all")
    ap.add_argument("--impostors", type=int, default=300000)
    ap.add_argument("--schemes", default=",".join(P.SCHEMES))
    ap.add_argument("--attack-victims", type=int, default=2000)
    a = ap.parse_args()
    schemes = ["raw"] + a.schemes.split(",")

    man = pd.read_csv(ROOT / "results" / "manifests" / f"{a.dataset}.csv", dtype=str, keep_default_na=False)
    pairs = Pairs.load(ROOT / "results" / "pairs" / f"{a.dataset}_{a.split}.npz", a.dataset, a.split)
    man = man.set_index("image_id").loc[pairs.image_ids]
    tdir = ROOT / "cache" / "templates" / "arciris" / a.dataset
    have = np.array([(tdir / f"{m}.npz").exists() for m in man["md5"]])
    X = np.zeros((len(man), P.DIM), np.float32)
    for n, m in enumerate(man["md5"]):
        if have[n]:
            X[n] = np.load(tdir / f"{m}.npz")["vector"]
    cls = man["class_id"].to_numpy().astype(str)
    print(f"{have.sum()}/{len(have)} embeddings available ({100 * (1 - have.mean()):.2f} % failed or missing)")

    rng = np.random.default_rng(1)
    ok = have[pairs.i] & have[pairs.j]
    gi = np.flatnonzero(pairs.genuine & ok)
    imp = np.flatnonzero(~pairs.genuine & ok)
    imp = rng.choice(imp, size=min(a.impostors, len(imp)), replace=False)
    sel = np.sort(np.concatenate([gi, imp]))
    ii, jj, gg = pairs.i[sel].astype(int), pairs.j[sel].astype(int), pairs.genuine[sel]
    print(f"{gg.sum()} genuine + {(~gg).sum()} impostor pairs", flush=True)

    out_dir = ROOT / "results" / "protection" / a.dataset
    out_dir.mkdir(parents=True, exist_ok=True)
    summary, sets = {}, {}
    for s in schemes:                                                     # 1. accuracy
        d = verify_scores(X, cls, ii, jj, s)
        m, sets[s] = metrics(d, gg)
        summary[s] = {"accuracy": m}
        print(s, {k: round(v, 3) for k, v in m.items()}, flush=True)
    thr = {f: sets["raw"].threshold_at_fmr(f) for f in (1e-3, 1e-4, 3e-5)}

    g_sel = rng.choice(gi, size=min(3000, len(gi)), replace=False)       # 2. revocability
    for s in schemes[1:]:
        d = verify_scores(X, cls, pairs.i[g_sel].astype(int), pairs.j[g_sel].astype(int), s, version_probe=2)
        t = sets[s].threshold_at_fmr(1e-3)
        summary[s]["revocability"] = {"mean_distance_old_template_new_key": float(d.mean()),
                                      "mean_distance_impostor": float(sets[s].i.mean()),
                                      "match_rate_pct_at_fmr_1e-3": float(100 * (d < t).mean())}
        print(s, "revocation", summary[s]["revocability"], flush=True)

    classes = pd.Series(np.arange(len(cls))).groupby(cls).apply(list)         # 3. unlinkability
    multi = [v for v in classes if len(v) >= 2]
    n_u = 3000
    ma, mb = np.empty(n_u, int), np.empty(n_u, int)
    for n in range(n_u):
        ma[n], mb[n] = rng.choice(multi[rng.integers(len(multi))], size=2, replace=False)
    na, nb = rng.integers(len(cls), size=n_u), rng.integers(len(cls), size=n_u)
    keep = cls[na] != cls[nb]
    na, nb = na[keep], nb[keep]
    for s in schemes:
        if s == "raw":
            mated, non = raw_distance(X[ma], X[mb]), raw_distance(X[na], X[nb])
        else:
            mated = P.distance(protect_images(X, cls, ma, "suite", s), protect_images(X, cls, mb, "vault", s), s)
            non = P.distance(protect_images(X, cls, na, "suite", s), protect_images(X, cls, nb, "vault", s), s)
        summary[s]["unlinkability"] = {"mean_mated": float(mated.mean()), "mean_non_mated": float(non.mean()),
                                       "D_sys": d_sys(mated, non), "D_sys_noise_floor": d_sys_null(mated, non, rng)}
        print(s, "unlinkability", summary[s]["unlinkability"], flush=True)

    victims = rng.choice(gi, size=min(a.attack_victims, len(gi)), replace=False)   # 4. stolen key + template
    vi, vj = pairs.i[victims].astype(int), pairs.j[victims].astype(int)
    summary["reference_genuine_accept_pct"] = {str(f): float(100 * (1 - sets["raw"].fnmr(t))) for f, t in thr.items()}
    for s in schemes[1:]:
        est = np.empty(len(vi))
        for c, rows in by_class(vi, cls).items():
            k = key(c, "suite")
            stored = P.protect_many(X[vi[rows]], k, s)
            for r, st in zip(rows, stored):
                est[r] = raw_distance(P.reconstruct(st, k, s)[None, :], X[vj[r]][None, :])[0]
        summary[s]["stolen_key_attack"] = {"mean_angle_rad": float(est.mean()),
                                           **{f"accepted_pct_at_fmr_{f:g}": float(100 * (est < t).mean()) for f, t in thr.items()}}
        print(s, "attack", summary[s]["stolen_key_attack"], flush=True)

    summary["thresholds_raw"] = {str(f): float(t) for f, t in thr.items()}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    L = [f"# ArcIris template protection on {a.dataset}", "",
         "| Scheme | EER % | FNMR % @ FMR 1e-3 | @ 1e-4 | @ 3e-5 | d' |", "|---|---|---|---|---|---|"]
    for s in schemes:
        m = summary[s]["accuracy"]
        L.append(f"| {s} | {m['eer_pct']:.2f} | {m['fnmr_at_fmr_1e-3_pct']:.2f} | {m['fnmr_at_fmr_1e-4_pct']:.2f} | "
                 f"{m['fnmr_at_fmr_3e-5_pct']:.2f} | {m['d_prime']:.2f} |")
    L += ["", "| Scheme | revoked: match % @ FMR 1e-3 | D_sys (floor) | stolen key + template, accepted % @ FMR 1e-4 | @ 3e-5 |",
          "|---|---|---|---|---|"]
    for s in schemes[1:]:
        r, u, at = summary[s]["revocability"], summary[s]["unlinkability"], summary[s]["stolen_key_attack"]
        L.append(f"| {s} | {r['match_rate_pct_at_fmr_1e-3']:.2f} | {u['D_sys']:.3f} ({u['D_sys_noise_floor']:.3f}) | "
                 f"{at['accepted_pct_at_fmr_0.0001']:.1f} | {at['accepted_pct_at_fmr_3e-05']:.1f} |")
    (out_dir / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
