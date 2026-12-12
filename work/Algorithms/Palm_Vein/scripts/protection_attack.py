"""What does an attacker gain if the protected template AND the key are stolen?

The scheme protects a leaked database (key kept apart). This script measures the residual risk
when the key leaks too, in the strongest simple setting: the attacker injects a reconstructed
code as a probe into the matcher (digital attack, no sensor involved) against the victim's
enrolled template, and we count how often the matcher accepts it.

Attacker = holds `protect_template(T_victim)` and the victim's key, inverts it with
`protection.invert_template` (exact on the stored cells), fills the cells he does not know either
(a) at random or (b) with the nearest known cell (orientation fields are smooth), and injects the
result. Success = distance to the victim's OTHER genuine captures below the threshold of the
system (FMR 1e-3 and 1e-4, fixed on raw impostor distances). Also swept: the share of cells known.

    python scripts/protection_attack.py --dataset polyu_nir --split test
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
from scipy.ndimage import distance_transform_edt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import protection_eval as PE  # noqa: E402
from palm_vault import protection as P  # noqa: E402
from palm_vault.evaluation.metrics import ScoreSet  # noqa: E402
from palm_vault.protocol.pairs import Pairs  # noqa: E402

FRACTIONS = (0.0, 0.125, 0.25, 0.5, 0.75, 1.0)


def _attack(task):
    """Reconstruct from `frac` of the cells (exactly inverted) and compare to the probe."""
    frac, fill, ii, jj, seed = task
    rng = np.random.default_rng(seed)
    out = np.empty(len(ii))
    for n, (a, b) in enumerate(zip(ii, jj)):
        t = PE._tpl(a)
        key = PE._key(PE._CLS[a], "suite")
        scheme = "perm_xor" if frac >= 1.0 or frac not in (0.5,) else "perm_xor_sub50"
        if frac == 0.5:       # the real sub50 scheme, inverted with the key
            bits, known = P.invert_template(P.protect_template(t, key, "perm_xor_sub50"), key)
        elif frac == 1.0:     # perm_xor: fully inverted
            bits, known = P.invert_template(P.protect_template(t, key, "perm_xor"), key)
        else:                 # hypothetical: a random share of cells known
            known = rng.random((32, 32)) < frac
            bits = np.where(known[..., None], t["bits"], 0).astype(np.uint8)
        bits = bits.copy()
        if not known.all():
            if fill == "random":
                code = rng.integers(0, 6, (32, 32))
                from palm_vault.algorithms.compcode import _BITS
                bits[~known] = _BITS[code][~known]
            else:             # nearest known neighbour
                if known.any():
                    idx = distance_transform_edt(~known, return_distances=False, return_indices=True)
                    bits = bits[idx[0], idx[1]]
                else:
                    bits[:] = 0
        recon = {"bits": bits, "mask": np.ones((32, 32), np.uint8)}
        out[n] = PE._ALGO.compare(recon, PE._tpl(b))
    return out


def _consistent_block(words, b, rng):
    """Attacker's guess for one b x b block: orientation assignment whose adjacent pairs are all
    in the recovered word set (hill climbing, ties broken towards equal neighbours)."""
    a = rng.integers(0, 6, (b, b))

    def local(y, x, o):
        sc = 0.0
        for dy, dx, vert in ((0, 1, 0), (0, -1, 0), (1, 0, 1), (-1, 0, 1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < b and 0 <= xx < b:
                n = a[yy, xx]
                w = (6 * o + n if dx >= 0 and dy >= 0 else 6 * n + o) + (36 if vert else 0)
                sc += (w in words) + 0.01 * (o == n)
        return sc

    for _ in range(6):
        changed = False
        for y in range(b):
            for x in range(b):
                o = int(np.argmax([local(y, x, k) for k in range(6)]))
                if o != a[y, x]:
                    a[y, x], changed = o, True
        if not changed:
            break
    return a


def _attack_bloom(task):
    """Key + stored Bloom template -> filter -> reconstructed orientation map -> raw CompCode distance."""
    scheme, ii, jj, seed = task
    from palm_vault.algorithms.compcode import _BITS
    rng = np.random.default_rng(seed)
    b = P.BLOOM_BLOCK[scheme]
    nb = 32 // b
    out, exact = np.empty(len(ii)), np.empty(len(ii))
    for n, (a, c) in enumerate(zip(ii, jj)):
        t = PE._tpl(a)
        key = PE._key(PE._CLS[a], "suite")
        f = P.bloom_unprotect(P.protect_template(t, key, scheme), key).reshape(nb, nb, P.BLOOM_WORDS)
        rec = np.zeros((32, 32), dtype=int)
        for by in range(nb):
            for bx in range(nb):
                words = set(np.flatnonzero(f[by, bx]).tolist())
                rec[by * b:(by + 1) * b, bx * b:(bx + 1) * b] = _consistent_block(words, b, rng)
        exact[n] = (rec == P._orientation_index(t["bits"])).mean()
        out[n] = PE._ALGO.compare({"bits": _BITS[rec], "mask": np.ones((32, 32), np.uint8)}, PE._tpl(c))
    return np.concatenate([out, exact])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", default="polyu_nir")
    ap.add_argument("--split", default="test")
    ap.add_argument("--impostors", type=int, default=300000)
    ap.add_argument("--bloom-victims", type=int, default=600)
    ap.add_argument("--workers", type=int, default=max(1, (mp.cpu_count() or 2) - 2))
    a = ap.parse_args()

    from palm_vault.algorithms.base import load_gray
    from palm_vault.algorithms.registry import get_algorithm

    out_dir = ROOT / "results" / "protection" / f"{a.dataset}_{a.split}_attack"
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = Pairs.load(ROOT / "results" / "pairs" / f"{a.dataset}_{a.split}.npz", a.dataset, a.split)
    man = pd.read_csv(ROOT / "results" / "manifests" / f"{a.dataset}.csv", dtype=str,
                      keep_default_na=False).set_index("image_id").loc[pairs.image_ids]
    algo = get_algorithm("compcode")
    tp = [algo.extract(load_gray(ROOT / "data" / r.path), r.hand) for r in man.itertuples()]
    bundle = out_dir / "_templates.npz"
    np.savez(bundle, bits=np.stack([t["bits"] for t in tp]), mask=np.stack([t["mask"] for t in tp]),
             cls=man["class_id"].to_numpy().astype(str))
    masters = {z: np.random.default_rng(PE.MASTER_SEED).bytes(32).hex() for z in ("suite", "vault")}

    rng = np.random.default_rng(1)
    gi = np.flatnonzero(pairs.genuine)
    ims = rng.choice(np.flatnonzero(~pairs.genuine), size=min(a.impostors, int((~pairs.genuine).sum())), replace=False)
    summary = {}
    with ProcessPoolExecutor(a.workers, mp_context=mp.get_context("spawn"),
                             initializer=PE._init, initargs=(str(bundle), masters)) as pool:
        # system thresholds from raw impostor distances (no attack involved)
        raw_imp = PE.run(pool, "verify", "raw", pairs.i[ims].astype(int), pairs.j[ims].astype(int))
        raw_gen = PE.run(pool, "verify", "raw", pairs.i[gi].astype(int), pairs.j[gi].astype(int))
        sset = ScoreSet.from_scores(np.concatenate([raw_gen, raw_imp]), np.zeros(len(raw_gen) + len(raw_imp), int),
                                    np.concatenate([np.ones(len(raw_gen), bool), np.zeros(len(raw_imp), bool)]),
                                    "distance", "counted")
        thr = {f: sset.threshold_at_fmr(f) for f in (1e-3, 1e-4)}
        summary["thresholds"] = {str(k): float(v) for k, v in thr.items()}
        summary["reference_genuine_accept_pct"] = {str(f): float(100 * (raw_gen < t).mean()) for f, t in thr.items()}
        print("thresholds", summary["thresholds"], flush=True)

        ii, jj = pairs.i[gi].astype(int), pairs.j[gi].astype(int)
        for fill in ("random", "nearest"):
            for frac in FRACTIONS:
                if frac == 0.0 and fill == "nearest":
                    continue
                t0 = time.perf_counter()
                tasks = [(frac, fill, ii[s:s + 1500], jj[s:s + 1500], 100 + s) for s in range(0, len(ii), 1500)]
                d = np.concatenate(list(pool.map(_attack, tasks)))
                row = {"mean_distance": float(d.mean())}
                for f, t in thr.items():
                    row[f"accept_pct_at_fmr_{f:g}"] = float(100 * (d < t).mean())
                summary[f"{fill}|{frac}"] = row
                print(fill, frac, {k: round(v, 3) for k, v in row.items()}, f"{time.perf_counter() - t0:.0f}s", flush=True)


        for scheme in ("bloom_b2", "bloom_b4"):
            t0 = time.perf_counter()
            vsel = rng.choice(len(ii), size=min(a.bloom_victims, len(ii)), replace=False)
            step = 30
            tasks = [(scheme, ii[vsel[k:k + step]], jj[vsel[k:k + step]], 500 + k) for k in range(0, len(vsel), step)]
            res = list(pool.map(_attack_bloom, tasks))
            d = np.concatenate([r[:len(r) // 2] for r in res])
            ex = np.concatenate([r[len(r) // 2:] for r in res])
            row = {"mean_distance": float(d.mean()), "cells_exactly_recovered_pct": float(100 * ex.mean())}
            for f, t in thr.items():
                row[f"accept_pct_at_fmr_{f:g}"] = float(100 * (d < t).mean())
            summary[f"{scheme}|filter"] = row
            print(scheme, {k: round(v, 3) for k, v in row.items()}, f"{time.perf_counter() - t0:.0f}s", flush=True)

    bundle.unlink(missing_ok=True)
    (out_dir / "attack.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    L = ["# Attacker with protected template + key (injected reconstructed probe)", "",
         f"{len(gi)} victim captures. Thresholds (raw CompCode, FMR 1e-3 / 1e-4): "
         f"{summary['thresholds']}. A real genuine user is accepted "
         f"{summary['reference_genuine_accept_pct']} % of the time.", "",
         "| Cells known exactly | Fill of the rest | Mean distance | Accepted % (FMR 1e-3) | Accepted % (FMR 1e-4) |",
         "|---|---|---|---|---|"]
    for k, r in summary.items():
        if k.endswith("|filter"):
            L.append(f"| {k.split('|')[0]} (key + stored filter; {r['cells_exactly_recovered_pct']:.0f} % of cells recovered) | "
                     f"hill climbing | {r['mean_distance']:.3f} | {r['accept_pct_at_fmr_0.001']:.1f} | "
                     f"{r['accept_pct_at_fmr_0.0001']:.1f} |")
        elif "|" in k:
            fill, frac = k.split("|")
            L.append(f"| {float(frac) * 100:.1f} % | {fill} | {r['mean_distance']:.3f} | "
                     f"{r['accept_pct_at_fmr_0.001']:.1f} | {r['accept_pct_at_fmr_0.0001']:.1f} |")
    (out_dir / "attack.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    mp.freeze_support()
    main()
