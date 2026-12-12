"""Evaluate the cancelable CompCode templates (ISO/IEC 24745 properties) on a public dataset.

For one dataset split it measures, for the raw CompCode and for each protection scheme of
``palm_vault.protection``:

    1. Recognition performance (accuracy retention): EER, FNMR at FMR 1e-3 and 1e-4, d'.
       Image i of a pair is the enrolled template, protected with the key of its owner; image j
       is the live probe, transformed in memory with the claimed identity's key. Same pairs for
       every scheme (and the raw baseline), so the schemes are compared like for like.
    2. Revocability: the enrolled template is protected with the OLD key, the system now holds the
       NEW key. Genuine probes must no longer match (their scores must look like impostors).
    3. Unlinkability (Gomez-Barrero et al. 2018): the same person enrolled in two zones (suite and
       vault keys) versus two different persons. D_sys = 0 means a leaked suite database cannot be
       linked to a leaked vault database; 1 means fully linkable. A raw (unprotected) control
       shows the metric works, and a permutation null shows its noise floor.

Usage (from work/Algorithms/Palm_Vein/, with the project environment):

    python scripts/protection_eval.py --dataset polyu_nir --split test --impostors 300000

Output (git-ignored): results/protection/<dataset>_<split>/{summary.md, summary.json, det.png (DET and
unlinkability histograms)}. Only public datasets are used; no biometric data is written out except scores.
"""

import argparse
import json
import multiprocessing as mp
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from palm_vault import protection as P  # noqa: E402
from palm_vault.evaluation.metrics import ScoreSet  # noqa: E402
from palm_vault.protocol.pairs import Pairs  # noqa: E402

SCHEMES = ("raw",) + tuple(P.SCHEMES)  # main() adds the rejected ones with --rejected
MASTER_SEED = 20261208  # evaluation only: fixed so the run is reproducible

_B = _M = _CLS = _MASTER = _ALGO = None


def _init(bundle: str, masters_hex: dict) -> None:
    global _B, _M, _CLS, _MASTER, _ALGO
    from palm_vault.algorithms.registry import get_algorithm
    from palm_vault.runtime import limit_threads

    limit_threads(1)
    z = np.load(bundle, allow_pickle=False)
    _B, _M, _CLS = z["bits"], z["mask"], z["cls"]
    _MASTER = {k: bytes.fromhex(v) for k, v in masters_hex.items()}
    _ALGO = get_algorithm("compcode")


def _tpl(n: int) -> dict:
    return {"bits": _B[n], "mask": _M[n]}


def _key(person: str, zone: str, version: int = 1) -> bytes:
    return P.derive_key(_MASTER[zone], str(person), zone, b"eval", version)


def _work(task):
    kind, scheme, ii, jj = task
    out = np.full(len(ii), np.nan)
    for n, (a, b) in enumerate(zip(ii, jj)):
        if kind == "verify":
            if scheme == "raw":
                out[n] = _ALGO.compare(_tpl(a), _tpl(b))
            else:
                k = _key(_CLS[a], "suite")
                out[n] = P.compare_protected(_tpl(b), P.protect_template(_tpl(a), k, scheme), k)
        elif kind == "revoked":  # stored with the old key, system now holds the new one
            old, new = _key(_CLS[a], "suite", 1), _key(_CLS[a], "suite", 2)
            out[n] = P.compare_protected(_tpl(b), P.protect_template(_tpl(a), old, scheme), new)
        elif kind == "cross":  # a stored in the suite database, b stored in the vault database
            if scheme == "raw":
                out[n] = _ALGO.compare(_tpl(a), _tpl(b))
            else:
                pa = P.protect_template(_tpl(a), _key(_CLS[a], "suite"), scheme)
                pb = P.protect_template(_tpl(b), _key(_CLS[b], "vault"), scheme)
                out[n] = P.compare_cross_protected(pa, pb)
    return out


def run(pool, kind, scheme, ii, jj, chunk=2000):
    tasks = [(kind, scheme, ii[s:s + chunk], jj[s:s + chunk]) for s in range(0, len(ii), chunk)]
    return np.concatenate(list(pool.map(_work, tasks)))


def d_sys(mated, non, bins=40):
    """Global unlinkability measure D_sys in [0, 1] (Gomez-Barrero et al. 2018), histogram estimate:
    local D(s) = 2 LR/(1+LR) - 1 for LR = p(s|mated)/p(s|non-mated) > 1, else 0; D_sys = E_mated[D]."""
    mated, non = mated[np.isfinite(mated)], non[np.isfinite(non)]
    edges = np.linspace(min(mated.min(), non.min()), max(mated.max(), non.max()) + 1e-12, bins + 1)
    pm = np.histogram(mated, edges)[0] / len(mated)
    pn = np.histogram(non, edges)[0] / len(non)
    with np.errstate(divide="ignore", invalid="ignore"):
        lr = np.where(pn > 0, pm / pn, np.where(pm > 0, np.inf, 1.0))
        d = np.where(lr > 1, np.where(np.isinf(lr), 1.0, 2 * lr / (1 + lr) - 1), 0.0)
    return float((pm * d).sum())


def d_sys_null(mated, non, rng, reps=20, bins=40):
    """Noise floor: D_sys when the mated/non-mated labels are random (finite-sample bias)."""
    pooled = np.concatenate([mated[np.isfinite(mated)], non[np.isfinite(non)]])
    n = len(mated)
    vals = []
    for _ in range(reps):
        rng.shuffle(pooled)
        vals.append(d_sys(pooled[:n], pooled[n:], bins))
    return float(np.mean(vals))


def metrics(scores, genuine):
    status = np.where(np.isfinite(scores), 0, 1)
    s = ScoreSet.from_scores(scores, status, genuine, "distance", "counted")
    return {
        "n_genuine": s.n_genuine, "n_impostor": s.n_impostor,
        "fta_pairs_pct": float(100 * (status != 0).mean()),
        "eer_pct": 100 * s.eer(), "fnmr_at_fmr_1e-3_pct": 100 * s.fnmr_at_fmr(1e-3),
        "fnmr_at_fmr_1e-4_pct": 100 * s.fnmr_at_fmr(1e-4), "d_prime": s.decidability(),
    }, s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="polyu_nir")
    ap.add_argument("--split", default="test")
    ap.add_argument("--impostors", type=int, default=300000, help="impostor pairs sampled (all genuine are used)")
    ap.add_argument("--workers", type=int, default=max(1, (mp.cpu_count() or 2) - 2))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rejected", action="store_true", help="also evaluate the rejected schemes (sub50, fold2)")
    a = ap.parse_args()
    global SCHEMES
    if a.rejected:
        SCHEMES = ("raw",) + tuple(P.ALL_SCHEMES)

    from palm_vault.algorithms.base import load_gray
    from palm_vault.algorithms.registry import get_algorithm

    out_dir = ROOT / "results" / "protection" / f"{a.dataset}_{a.split}"
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = Pairs.load(ROOT / "results" / "pairs" / f"{a.dataset}_{a.split}.npz", a.dataset, a.split)
    man = pd.read_csv(ROOT / "results" / "manifests" / f"{a.dataset}.csv", dtype=str, keep_default_na=False)
    man = man.set_index("image_id").loc[pairs.image_ids]

    algo = get_algorithm("compcode")
    bits, masks = [], []
    t0 = time.perf_counter()
    for r in man.itertuples():
        t = algo.extract(load_gray(ROOT / "data" / r.path), r.hand)
        bits.append(t["bits"]), masks.append(t["mask"])
    cls = man["class_id"].to_numpy().astype(str)
    print(f"extracted {len(bits)} templates in {time.perf_counter() - t0:.0f} s")
    bundle = out_dir / "_templates.npz"  # raw biometric templates: git-ignored, delete after the run
    np.savez(bundle, bits=np.stack(bits), mask=np.stack(masks), cls=cls)

    rng = np.random.default_rng(a.seed)
    gi = np.flatnonzero(pairs.genuine)
    ii_ = np.flatnonzero(~pairs.genuine)
    ii_ = rng.choice(ii_, size=min(a.impostors, len(ii_)), replace=False)
    sel = np.sort(np.concatenate([gi, ii_]))
    pi, pj, pg = pairs.i[sel].astype(int), pairs.j[sel].astype(int), pairs.genuine[sel]
    print(f"{pg.sum()} genuine + {(~pg).sum()} impostor pairs ({a.dataset} {a.split})")

    mrng = np.random.default_rng(MASTER_SEED)
    masters = {z: mrng.bytes(32).hex() for z in ("suite", "vault")}
    summary, scores = {}, {}
    with ProcessPoolExecutor(a.workers, mp_context=mp.get_context("spawn"),
                             initializer=_init, initargs=(str(bundle), masters)) as pool:
        # 1. accuracy retention
        for scheme in SCHEMES:
            t0 = time.perf_counter()
            sc = run(pool, "verify", scheme, pi, pj)
            dt = time.perf_counter() - t0
            m, sset = metrics(sc, pg)
            m["ms_per_pair_wall"] = 1000 * dt / len(sc)
            summary[scheme] = {"accuracy": m}
            scores[scheme] = sset
            if scheme != "raw":
                m["max_abs_diff_vs_raw"] = float(np.nanmax(np.abs(sc - scores["_raw_scores"])))
            else:
                scores["_raw_scores"] = sc
            print(scheme, {k: round(v, 4) if isinstance(v, float) else v for k, v in m.items()}, flush=True)

        # 2. revocability on genuine pairs: old template + new key
        gsel = rng.choice(gi, size=min(3000, len(gi)), replace=False)
        for scheme in SCHEMES[1:]:
            old = run(pool, "revoked", scheme, pairs.i[gsel].astype(int), pairs.j[gsel].astype(int))
            sset = scores[scheme]
            thr = sset.threshold_at_fmr(1e-3)
            ok = old[np.isfinite(old)]
            summary[scheme]["revocability"] = {
                "pairs": int(len(old)), "mean_distance_old_template_new_key": float(ok.mean()),
                "mean_distance_impostor": float(sset.i[np.isfinite(sset.i)].mean()),
                "match_rate_pct_at_fmr_1e-3": float(100 * (ok < thr).mean()),
                "expected_if_unrelated_pct": 0.1,
            }
            print(scheme, "revocation", summary[scheme]["revocability"], flush=True)

        # 3. unlinkability: same person in suite + vault vs two different persons
        cls_arr = np.asarray(cls)
        by_cls = pd.Series(np.arange(len(cls_arr))).groupby(cls_arr).apply(list)
        multi = [v for v in by_cls if len(v) >= 2]
        n_u = 4000
        ma = np.empty(n_u, int)
        mb = np.empty(n_u, int)
        for n in range(n_u):
            v = multi[rng.integers(len(multi))]
            ma[n], mb[n] = rng.choice(v, size=2, replace=False)
        na = rng.integers(len(cls_arr), size=n_u)
        nb = rng.integers(len(cls_arr), size=n_u)
        keep = cls_arr[na] != cls_arr[nb]
        na, nb = na[keep], nb[keep]
        for scheme in SCHEMES:
            mated = run(pool, "cross", scheme, ma, mb)
            non = run(pool, "cross", scheme, na, nb)
            res = {"mated_pairs": int(len(mated)), "non_mated_pairs": int(len(non)),
                   "mean_mated": float(np.nanmean(mated)), "mean_non_mated": float(np.nanmean(non)),
                   "D_sys": d_sys(mated, non), "D_sys_noise_floor": d_sys_null(mated, non, rng)}
            summary.setdefault(scheme, {})["unlinkability"] = res
            scores[f"unl_{scheme}"] = (mated, non)
            print(scheme, "unlinkability", res, flush=True)

    bundle.unlink(missing_ok=True)  # do not leave raw templates on disk
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    write_markdown(out_dir, a, summary)
    plot(out_dir, scores)
    print("written", out_dir)


def write_markdown(out_dir, a, s):
    L = [f"# CompCode template protection on {a.dataset} ({a.split})", "",
         "Same pairs for every row. Threshold for FNMR fixed on the same sample (comparison between schemes only; "
         "the project's dev/test thresholds are in the Report).", "",
         "| Scheme | Impostor pairs | EER % | FNMR % @ FMR 1e-3 | FNMR % @ FMR 1e-4 | d' | max abs score diff vs raw |",
         "|---|---|---|---|---|---|---|"]
    for k in SCHEMES:
        m = s[k]["accuracy"]
        L.append(f"| {k} | {m['n_impostor']} | {m['eer_pct']:.2f} | {m['fnmr_at_fmr_1e-3_pct']:.2f} | "
                 f"{m['fnmr_at_fmr_1e-4_pct']:.2f} | {m['d_prime']:.2f} | {m.get('max_abs_diff_vs_raw', 0):.2g} |")
    L += ["", "## Revocability (old template, new key)", "",
          "| Scheme | mean distance | impostor mean | match rate % @ FMR 1e-3 (unrelated: 0.1) |", "|---|---|---|---|"]
    for k in SCHEMES[1:]:
        r = s[k]["revocability"]
        L.append(f"| {k} | {r['mean_distance_old_template_new_key']:.3f} | {r['mean_distance_impostor']:.3f} | "
                 f"{r['match_rate_pct_at_fmr_1e-3']:.2f} |")
    L += ["", "## Unlinkability (suite vs vault database)", "",
          "| Scheme | mean mated | mean non-mated | D_sys | noise floor |", "|---|---|---|---|---|"]
    for k in SCHEMES:
        u = s[k]["unlinkability"]
        L.append(f"| {k} | {u['mean_mated']:.3f} | {u['mean_non_mated']:.3f} | {u['D_sys']:.3f} | "
                 f"{u['D_sys_noise_floor']:.3f} |")
    (out_dir / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def plot(out_dir, scores):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    for k in SCHEMES:
        fmr, fnmr = scores[k].det_curve()
        ax[0].plot(fmr, fnmr, label=k, lw=1.6 if k != "raw" else 2.4, ls="-" if k != "raw" else "--")
    ax[0].set(xscale="log", yscale="log", xlabel="FMR", ylabel="FNMR", title="DET: raw vs protected")
    ax[0].legend()
    ax[0].grid(alpha=.3)
    for k, c in (("raw", "tab:red"), ("perm_xor", "tab:blue"), ("bloom_b4", "tab:green")):
        mated, non = scores[f"unl_{k}"]
        ax[1].hist(non[np.isfinite(non)], 60, alpha=.45, color="grey", density=True,
                   label="non-mated" if k == "raw" else None)
        ax[1].hist(mated[np.isfinite(mated)], 60, alpha=.55, color=c, density=True, label=f"mated, {k}")
    ax[1].set(xlabel="distance between suite and vault templates", title="Unlinkability")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(out_dir / "det.png", dpi=150)


if __name__ == "__main__":
    mp.freeze_support()
    main()
