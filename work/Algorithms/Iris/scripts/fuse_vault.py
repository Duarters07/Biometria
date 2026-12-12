"""Vault fusion on public data: marginal PDFs, joint left/right iris distribution, AND vs weighted sum.

Commitments of the Module 7 report (module7-report-1.pdf, sections 2-3), on datasets only:

    iris  CASIA-Iris-Thousand (binocular camera: left/k and right/k of one subject are one capture)
    palm  PolyU NIR (CompCode scores already computed, cross-session genuine pairs)

1. Presentations = (left/k, right/k) of one subject with both templates. All pairs of
   presentations give genuine (same subject) and impostor (different subjects) score PAIRS
   (d_L, d_R): the empirical JOINT distribution of the two eyes, with its correlation.
2. Normalisation (dev impostors, per trait): s = (median - d) / (1.4826 MAD), capped to [-10, 40].
   Impostors sit near 0, genuine attempts are high.
3. Rules (per candidate, all three scores against the same signatory):
       AND  : d_L < t_I, d_R < t_I, d_P < t_P                       (Report 2)
       SUM  : s_L >= f_I, s_R >= f_I, s_P >= f_P and s_L + s_R + w s_P >= tau
4. FAR per attempt and candidate:
       iris pair  EMPIRICAL joint (all impostor presentation pairs, correlation included)
       palm       independent of the iris (different modality): its marginal is CONVOLVED with
                  the distribution of s_L + s_R, both cut at the floors.
   Vault FAR = 4 candidates x 3 attempts x FAR per attempt <= 1e-9  ->  target 8.33e-11.
   Check of the independence assumption: tail of the iris pair from the empirical joint vs from
   the product (convolution) of the two eye marginals.
5. FRR: genuine binocular attempts of the test split, each subject with a random PolyU palm
   (virtual user), repeated over 20 random pairings. Retries: per-subject failure rate p,
   FRR with r retries = mean over subjects of p^(r+1) (keeps the "goats").
6. Pareto: floors and weight searched on dev, best FRR for each FAR target; the chosen setting
   is reported on test. AND frontier over (t_I, t_P) on the same targets.

Usage (from work/Algorithms/Iris/):
    python scripts/fuse_vault.py
Writes work/Measurements/fusion/ (fusion.md, fusion_data.npz, figures; no images of people).
"""

import json
import time
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from iris_vault.paths import CACHE, RESULTS  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
PALM = ROOT / "work" / "Algorithms" / "Palm_Vein" / "results" / "scores" / "compcode"
OUT = ROOT / "work" / "Measurements" / "fusion"
TARGET_VAULT = 1e-9
N_CAND, N_ATT = 4, 3
TARGET = TARGET_VAULT / (N_CAND * N_ATT)
T_IRIS, T_PALM = 1.2068077325820925, 0.3911290466785431     # Report 2 thresholds (AND)
CAP = (-10.0, 40.0)
H = 0.05                                                      # grid step of the convolution
SEEDS = 20
MARGIN = 10              # tau chosen on dev for TARGET / MARGIN (test tails are heavier than dev)
SPOOF_MAX = 1e-5          # with a perfect palm spoof, the two irises alone must keep FAR <= this per attempt
TAIL_Q = 1e-4             # sensitivity: exponential tail fitted above this exceedance level
rng0 = np.random.default_rng(7)


# ---------------------------------------------------------------- data
def iris_split(split, manifest):
    ids = np.load(RESULTS / "scores" / "arciris" / f"casia_thousand_{split}.npz")["image_ids"]
    vec = {}
    for iid in ids:
        f = CACHE / "templates" / "arciris" / "casia_thousand" / f"{manifest.loc[iid, 'md5']}.npz"
        if f.exists():
            vec[iid] = np.load(f)["vector"].astype(np.float64)
    pres, subj = [], []
    for iid in ids:
        _, s, eye, k = iid.split("/")
        if eye == "left" and iid in vec and f"casia_thousand/{s}/right/{k}" in vec:
            pres.append((vec[iid], vec[f"casia_thousand/{s}/right/{k}"]))
            subj.append(s)
    L = np.array([p[0] for p in pres]); R = np.array([p[1] for p in pres])
    L /= np.linalg.norm(L, axis=1, keepdims=True); R /= np.linalg.norm(R, axis=1, keepdims=True)
    subj = np.array(subj)
    iu = np.triu_indices(len(subj), 1)
    dl = np.arccos(np.clip(L @ L.T, -1, 1))[iu].astype(np.float32)
    dr = np.arccos(np.clip(R @ R.T, -1, 1))[iu].astype(np.float32)
    gen = subj[iu[0]] == subj[iu[1]]
    return dict(dl=dl, dr=dr, gen=gen, subj_i=subj[iu[0]], n_pres=len(subj), n_subj=len(set(subj)))


def palm_split(split):
    z = np.load(PALM / f"polyu_nir_{split}.npz")
    ok = z["status"] == 0
    palm = np.array([x.split("/")[1] for x in z["image_ids"]])
    g = ok & z["genuine"]
    per = {}
    for d, p in zip(z["score"][g], palm[z["i"][g]]):
        per.setdefault(p, []).append(d)
    return dict(gen=z["score"][g], imp=z["score"][ok & ~z["genuine"]],
                per={k: np.array(v) for k, v in per.items()})


# ---------------------------------------------------------------- normalisation and rules
def norm_params(d_imp):
    med = float(np.median(d_imp))
    mad = float(np.median(np.abs(d_imp - med))) * 1.4826
    return med, mad


def norm(d, p):
    return np.clip((p[0] - d) / p[1], *CAP)


def pmf(values, lo, hi, weights=None):
    edges = np.arange(lo, hi + H, H)
    h, _ = np.histogram(values, bins=edges, weights=weights)
    return h / len(values), edges[:-1]


def far_sum(iris_imp_sum, palm_imp, f_i_ok, f_p, w, tau=None):
    """FAR per attempt of the SUM rule: empirical iris-pair sum (cut at floors) * palm (cut), convolved."""
    lo = 2 * CAP[0] + w * CAP[0]
    pi_, gi = pmf(iris_imp_sum, 2 * CAP[0], 2 * CAP[1] + H)
    pi_ = pi_ * 1.0
    pp_full = palm_imp
    keep = pp_full >= f_p
    pp, gp = pmf(w * pp_full[keep], w * CAP[0], w * CAP[1] + H)
    pp = pp * (keep.sum() / len(pp_full))                   # mass removed by the floor
    pi_ = pi_ * (f_i_ok.sum() / len(f_i_ok)) / max(pi_.sum(), 1e-300)  # iris mass after the floors
    conv = np.convolve(pi_, pp)
    grid = gi[0] + gp[0] + H * np.arange(len(conv))
    sf = np.cumsum(conv[::-1])[::-1]                       # P(sum >= grid)
    return grid, sf


def pmf_tail(values, lo, hi, mass=1.0):
    """pmf on the grid with the empirical histogram below the (1 - TAIL_Q) quantile and a fitted
    exponential tail above it (mean excess), so that scores beyond the observed maximum are possible."""
    edges = np.arange(lo, hi + H, H)
    u = np.quantile(values, 1 - TAIL_Q)
    exc = values[values > u] - u
    beta = max(float(exc.mean()), 1e-6)
    body = values[values <= u]
    h, _ = np.histogram(body, bins=edges)
    p = h / len(values)
    sf_edges = np.where(edges[:-1] >= u, TAIL_Q * np.exp(-(edges[:-1] - u) / beta), np.nan)
    sf_next = np.where(edges[1:] >= u, TAIL_Q * np.exp(-(edges[1:] - u) / beta), np.nan)
    tail = np.where(edges[:-1] >= u, sf_edges - sf_next, 0.0)
    return np.nan_to_num(p + tail) * mass, edges[:-1]


def far_sum_tail(iris_imp_sum, mass_i, palm_imp, f_p, w):
    """Same as far_sum, with exponential tails beyond the observed scores (sensitivity check)."""
    pi_, gi = pmf_tail(iris_imp_sum, 2 * CAP[0], 4 * CAP[1], mass_i)
    keep = palm_imp >= f_p
    pp, gp = pmf_tail(w * palm_imp[keep], w * CAP[0], 2 * w * CAP[1], keep.mean())
    conv = np.convolve(pi_, pp)
    grid = gi[0] + gp[0] + H * np.arange(len(conv))
    return grid, np.cumsum(conv[::-1])[::-1]


def tau_for(grid, sf, target):
    idx = np.nonzero(sf <= target)[0]
    return grid[idx[0]] if len(idx) else np.inf


# ---------------------------------------------------------------- main
def main():
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    man = pd.read_csv(RESULTS / "manifests" / "casia_thousand.csv", dtype=str, keep_default_na=False).set_index("image_id")
    I = {s: iris_split(s, man) for s in ("dev", "test")}
    P = {s: palm_split(s) for s in ("dev", "test")}
    print(f"data loaded {time.time() - t0:.0f} s")

    res = {"counts": {}, "rho": {}}
    for s in ("dev", "test"):
        g = I[s]["gen"]
        res["counts"][s] = dict(presentations=I[s]["n_pres"], subjects=I[s]["n_subj"],
                                iris_genuine_pairs=int(g.sum()), iris_impostor_pairs=int((~g).sum()),
                                palm_genuine=len(P[s]["gen"]), palm_impostor=len(P[s]["imp"]))
        for k, m in (("genuine", g), ("impostor", ~g)):
            res["rho"][f"{s}_{k}"] = float(np.corrcoef(I[s]["dl"][m], I[s]["dr"][m])[0, 1])
    print(json.dumps(res, indent=1))

    # normalisation from dev impostors
    pI = norm_params(np.concatenate([I["dev"]["dl"][~I["dev"]["gen"]], I["dev"]["dr"][~I["dev"]["gen"]]]))
    pP = norm_params(P["dev"]["imp"])
    res["norm"] = dict(iris_median=pI[0], iris_mad=pI[1], palm_median=pP[0], palm_mad=pP[1])

    def scores(s):
        d = I[s]
        sl, sr = norm(d["dl"], pI), norm(d["dr"], pI)
        return sl, sr, d["gen"]
    S = {s: scores(s) for s in ("dev", "test")}
    sP = {s: (norm(P[s]["imp"], pP), {k: norm(v, pP) for k, v in P[s]["per"].items()}) for s in ("dev", "test")}

    # floors as normalised values at per-trait impostor FMR levels (dev)
    def floor_at(imp_s, fmr):
        return float(np.quantile(imp_s, 1 - fmr))
    sl_d, sr_d, g_d = S["dev"]
    iris_imp_d = np.concatenate([sl_d[~g_d], sr_d[~g_d]])
    palm_imp_d = sP["dev"][0]

    # ---- tail check: empirical joint vs product of marginals (iris pair, impostors, dev)
    a, b = sl_d[~g_d], sr_d[~g_d]
    emp = a + b
    pa, ga = pmf(a, *CAP); pb, _ = pmf(b, *CAP)
    conv = np.convolve(pa, pb); grid2 = 2 * ga[0] + H * np.arange(len(conv))
    sf_prod = np.cumsum(conv[::-1])[::-1]
    xs = np.arange(0, 20.5, 0.5)
    tail = [(float(x), float(np.mean(emp >= x)), float(np.interp(x, grid2, sf_prod))) for x in xs]
    res["tail_check"] = tail

    # ---- palm virtual users (one random PolyU palm per CASIA subject), genuine attempts
    def genuine_attempts(split, seed):
        rng = np.random.default_rng(seed)
        sl, sr, g = S[split]
        subj = I[split]["subj_i"][g]
        palms = sorted(sP[split][1])
        subjects = sorted(set(subj))
        assign = {u: palms[rng.integers(len(palms))] for u in subjects}
        sp = np.array([sP[split][1][assign[u]][rng.integers(len(sP[split][1][assign[u]]))] for u in subj])
        dp = pP[0] - sp * pP[1]                              # back to distance for the AND rule
        dl, dr = I[split]["dl"][g], I[split]["dr"][g]
        return sl[g], sr[g], sp, dl, dr, dp, subj

    def frr_retries(fail, subj):
        df = pd.DataFrame({"u": subj, "f": fail}).groupby("u")["f"].mean()
        return [float(np.mean(df.values ** (r + 1))) for r in range(3)]

    # ---- configurations searched on dev
    iris_floor_fmr = [1e-1, 3e-2, 1e-2, 3e-3, 1e-3, 3e-4, 1e-4]
    palm_floor_fmr = [1e-1, 1e-2, 1e-3, 1e-4]
    weights = [0.5, 1.0, 1.5, 2.0]
    targets = np.logspace(-14, -6, 17)
    gd = [genuine_attempts("dev", 100 + k) for k in range(3)]
    configs = []
    for fi in iris_floor_fmr:
        f_i = floor_at(iris_imp_d, fi)
        ok_i = (a >= f_i) & (b >= f_i)
        isum = emp[ok_i]
        for fp in palm_floor_fmr:
            f_p = floor_at(palm_imp_d, fp)
            for w in weights:
                grid, sf = far_sum(isum, palm_imp_d, ok_i, f_p, w)
                taus = [tau_for(grid, sf, t) for t in targets]
                frr = []
                for tau in taus:
                    fr = np.mean([np.mean(~((x[0] >= f_i) & (x[1] >= f_i) & (x[2] >= f_p) &
                                            (x[0] + x[1] + w * x[2] >= tau))) for x in gd])
                    frr.append(float(fr))
                configs.append(dict(fi=fi, fp=fp, w=w, f_i=f_i, f_p=f_p, taus=taus, frr_dev=frr,
                                    spoof_dev=float(ok_i.mean())))
    print(f"grid searched {time.time() - t0:.0f} s")

    # AND frontier. Eyes: product of the per-eye FMR times kappa, the excess of the empirical joint
    # over independence measured where it is observable (Module 5: do not assume independence).
    imp_d_l, imp_d_r = I["dev"]["dl"][~g_d], I["dev"]["dr"][~g_d]
    both = np.concatenate([imp_d_l, imp_d_r])
    kappa = 1.0
    for q in (1e-2, 3e-3, 1e-3):
        t = float(np.quantile(both, q))
        kappa = max(kappa, float(np.mean((imp_d_l < t) & (imp_d_r < t))) / q ** 2)
    res["kappa_eyes"] = kappa
    palm_d_imp = P["dev"]["imp"]
    and_grid = []
    for qi in np.logspace(-6, -2, 17):
        ti = float(np.quantile(both, qi))
        for qp in np.logspace(-6, -1, 21):
            tp = float(np.quantile(palm_d_imp, qp))
            far = kappa * qi * qi * qp
            fr = np.mean([np.mean(~((x[3] < ti) & (x[4] < ti) & (x[5] < tp))) for x in gd])
            and_grid.append(dict(ti=ti, tp=tp, qi=qi, qp=qp, far=far, frr_dev=float(fr)))

    # ---- choose on dev at TARGET / MARGIN, report on test over 20 virtual-user pairings
    k_t = int(np.argmin(np.abs(np.log10(targets) - np.log10(TARGET / MARGIN))))
    sl_t, sr_t, g_t = S["test"]
    a_t, b_t = sl_t[~g_t], sr_t[~g_t]
    tests = [genuine_attempts("test", 1000 + seed) for seed in range(SEEDS)]

    def frr_test(rule):
        v = np.array([frr_retries(rule(x), x[6]) for x in tests])
        return v.mean(0).tolist(), v.std(0).tolist()

    and_ok = [c for c in and_grid if c["far"] <= TARGET / MARGIN]
    best_and = min(and_ok, key=lambda c: c["frr_dev"])
    rows = []
    m, sd = frr_test(lambda x: ~((x[3] < T_IRIS) & (x[4] < T_IRIS) & (x[5] < T_PALM)))
    rows.append(dict(rule="AND, Report 2 thresholds", far_vault=N_CAND * N_ATT * kappa * 3e-5 * 3e-5 * 1e-4,
                     far_note="kappa x product", spoof=kappa * 9e-10, frr=m, std=sd))
    m, sd = frr_test(lambda x: ~((x[3] < best_and["ti"]) & (x[4] < best_and["ti"]) & (x[5] < best_and["tp"])))
    rows.append(dict(rule=f"AND, Pareto (eye FMR {best_and['qi']:.1e}, palm {best_and['qp']:.1e})",
                     far_vault=N_CAND * N_ATT * best_and["far"], far_note="kappa x product",
                     spoof=kappa * best_and["qi"] ** 2, frr=m, std=sd))
    chosen = None
    for lim in (None, 1e-4, 1e-5, 1e-6):
        pool = [c for c in configs if lim is None or c["spoof_dev"] <= lim]
        c = min(pool, key=lambda c: c["frr_dev"][k_t])
        tau = c["taus"][k_t]
        ok_t = (a_t >= c["f_i"]) & (b_t >= c["f_i"])
        gt, sft = far_sum((a_t + b_t)[ok_t], sP["test"][0], ok_t, c["f_p"], c["w"])
        gtt, sftt = far_sum_tail((a_t + b_t)[ok_t], ok_t.mean(), sP["test"][0], c["f_p"], c["w"])
        m, sd = frr_test(lambda x: ~((x[0] >= c["f_i"]) & (x[1] >= c["f_i"]) & (x[2] >= c["f_p"]) &
                                     (x[0] + x[1] + c["w"] * x[2] >= tau)))
        row = dict(rule=f"SUM, spoof limit {lim:g}" if lim else "SUM, no spoof limit",
                   far_vault=N_CAND * N_ATT * float(np.interp(tau, gt, sft)),
                   far_vault_tail=N_CAND * N_ATT * float(np.interp(tau, gtt, sftt)),
                   far_note="convolution, test", spoof=float(np.mean(ok_t & (a_t + b_t + c["w"] * CAP[1] >= tau))),
                   frr=m, std=sd, iris_floor_fmr=c["fi"], palm_floor_fmr=c["fp"], w=c["w"], tau=float(tau),
                   f_i=c["f_i"], f_p=c["f_p"])
        rows.append(row)
        if lim == SPOOF_MAX:
            chosen = row
    res["rows"] = rows
    res["chosen"] = chosen
    best = dict(f_i=chosen["f_i"], f_p=chosen["f_p"], w=chosen["w"])
    tau = chosen["tau"]

    # Pareto frontiers (dev) for the figure
    safe = [c for c in configs if c["spoof_dev"] <= SPOOF_MAX]
    front_sum = [min(c["frr_dev"][k] for c in safe) for k in range(len(targets))]
    front_and = []
    for t in targets:
        okk = [c["frr_dev"] for c in and_grid if c["far"] <= t and kappa * c["qi"] ** 2 <= SPOOF_MAX]
        front_and.append(min(okk) if okk else np.nan)
    res["pareto"] = dict(targets=targets.tolist(), sum=front_sum, and_=front_and)
    (OUT / "fusion.json").write_text(json.dumps(res, indent=1, default=float))

    # data for the slides (2-D densities; no images of people)
    tg = S["test"]
    sub = rng0.choice(np.nonzero(~tg[2])[0], 200000, replace=False)
    np.savez_compressed(OUT / "fusion_data.npz",
                        gen_l=I["test"]["dl"][tg[2]], gen_r=I["test"]["dr"][tg[2]],
                        imp_l=I["test"]["dl"][sub], imp_r=I["test"]["dr"][sub],
                        palm_gen=P["test"]["gen"], palm_imp=rng0.choice(P["test"]["imp"], 200000, replace=False),
                        targets=targets, front_sum=front_sum, front_and=front_and,
                        tail=np.array(tail), norm=np.array([pI[0], pI[1], pP[0], pP[1]]),
                        chosen=np.array([best["f_i"], best["f_p"], best["w"], tau]))
    # histograms for the interactive FAR calculator of the slides (test split, step 0.25)
    e = np.arange(CAP[0], CAP[1] + 0.25, 0.25)
    h2, _, _ = np.histogram2d(a_t, b_t, bins=[e, e])
    hp, _ = np.histogram(sP["test"][0], bins=e)
    xg = genuine_attempts("test", 4242)
    pick = np.random.default_rng(5).choice(len(xg[0]), 4000, replace=False)
    calc = dict(edges=e[:-1].tolist(), step=0.25, iris2d_counts=h2.astype(int).tolist(), iris_n=int(len(a_t)),
                palm_counts=hp.astype(int).tolist(), palm_n=int(len(sP["test"][0])),
                gen=np.round(np.c_[xg[0][pick], xg[1][pick], xg[2][pick]], 2).tolist(),
                gen_user=xg[6][pick].tolist(), n_cand=N_CAND, n_att=N_ATT)
    (OUT / "calculator.json").write_text(json.dumps(calc))
    figures(res, I, P, S, sP, best, tau, targets, front_sum, front_and, tail)
    write_md(res)
    print(f"done {time.time() - t0:.0f} s")


# ---------------------------------------------------------------- figures and text
def figures(res, I, P, S, sP, best, tau, targets, front_sum, front_and, tail):
    plt.rcParams.update({"font.size": 9})
    # 1. marginal PDFs (distances)
    fig, ax = plt.subplots(1, 3, figsize=(11, 3))
    g = I["test"]["gen"]
    for k, (lab, d) in enumerate((("Left iris (ArcIris)", I["test"]["dl"]), ("Right iris (ArcIris)", I["test"]["dr"]))):
        bins = np.linspace(0, 2.0, 120)
        ax[k].hist(d[~g], bins, density=True, color="#c0392b", alpha=.45, label="impostor")
        ax[k].hist(d[g], bins, density=True, color="#2e8b57", alpha=.55, label="genuine")
        ax[k].axvline(T_IRIS, ls="--", c="k", lw=1)
        ax[k].set_title(lab); ax[k].set_xlabel("angular distance")
    bins = np.linspace(0.1, 0.52, 120)
    ax[2].hist(P["test"]["imp"], bins, density=True, color="#c0392b", alpha=.45, label="impostor")
    ax[2].hist(P["test"]["gen"], bins, density=True, color="#2e8b57", alpha=.55, label="genuine")
    ax[2].axvline(T_PALM, ls="--", c="k", lw=1); ax[2].set_title("Palm vein (CompCode)"); ax[2].set_xlabel("distance")
    ax[0].set_ylabel("density"); ax[2].legend(frameon=False)
    plt.tight_layout(); plt.savefig(OUT / "marginals.png", dpi=170); plt.close()

    # 2. joint left/right (test), density contours
    fig, ax = plt.subplots(figsize=(5, 4.6))
    dl, dr = I["test"]["dl"], I["test"]["dr"]
    rng = np.random.default_rng(1)
    im = rng.choice(np.nonzero(~g)[0], 60000, replace=False)
    ax.scatter(dl[im], dr[im], s=1, c="#c0392b", alpha=.08, rasterized=True)
    ax.scatter(dl[g], dr[g], s=1, c="#2e8b57", alpha=.15, rasterized=True)
    ax.plot([0, T_IRIS, T_IRIS], [T_IRIS, T_IRIS, 0], c="k", lw=1.5, label="AND (Report 2)")
    ax.set_xlim(0, 1.9); ax.set_ylim(0, 1.9); ax.set_xlabel("left iris distance"); ax.set_ylabel("right iris distance")
    ax.set_title(f"Joint scores, CASIA test  (rho gen {res['rho']['test_genuine']:.2f}, imp {res['rho']['test_impostor']:.2f})")
    ax.legend(frameon=False, loc="upper left")
    plt.tight_layout(); plt.savefig(OUT / "joint_lr.png", dpi=170); plt.close()

    # 3. tail check
    t = np.array(tail)
    fig, ax = plt.subplots(figsize=(5, 3.4))
    ax.semilogy(t[:, 0], np.maximum(t[:, 1], 1e-9), "o-", ms=3, label="empirical joint")
    ax.semilogy(t[:, 0], np.maximum(t[:, 2], 1e-12), "s--", ms=3, label="product of marginals")
    ax.set_xlabel("s_L + s_R (normalised)"); ax.set_ylabel("P(impostor sum >= x)")
    ax.set_title("Iris pair: joint vs independence (dev impostors)"); ax.legend(frameon=False)
    plt.tight_layout(); plt.savefig(OUT / "tail_check.png", dpi=170); plt.close()

    # 4. Pareto frontier
    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    ax.semilogx(targets * N_CAND * N_ATT, 100 * np.array(front_and), "o-", c="#7f8c8d", label="AND (best thresholds)")
    ax.semilogx(targets * N_CAND * N_ATT, 100 * np.array(front_sum), "o-", c="#1e2761", label="SUM with floors")
    ax.axvline(TARGET_VAULT, c="#c9a227", ls="--", label="FAR 1e-9")
    ax.set_xlabel("vault FAR (4 candidates x 3 attempts)"); ax.set_ylabel("FRR per attempt (%)")
    ax.set_title("Pareto frontier, dev"); ax.legend(frameon=False)
    plt.tight_layout(); plt.savefig(OUT / "pareto.png", dpi=170); plt.close()


def write_md(r):
    c = r["chosen"]
    f = lambda v: " / ".join(f"{100 * x:.2f} %" for x in v)  # noqa: E731
    lines = [
        "# Vault fusion on public data", "",
        "Iris: CASIA-Iris-Thousand (binocular presentations), palm: PolyU NIR (virtual users). "
        "Script: work/Algorithms/Iris/scripts/fuse_vault.py.", "",
        "## Counts", "", "| Split | Presentations | Subjects | Iris genuine pairs | Iris impostor pairs | Palm genuine | Palm impostor |",
        "|---|---|---|---|---|---|---|"]
    for s, v in r["counts"].items():
        lines.append(f"| {s} | {v['presentations']} | {v['subjects']} | {v['iris_genuine_pairs']} | {v['iris_impostor_pairs']} | {v['palm_genuine']} | {v['palm_impostor']} |")
    lines += ["", "## Left/right correlation (Pearson)", "",
              f"| | Genuine | Impostor |", "|---|---|---|",
              f"| dev | {r['rho']['dev_genuine']:.3f} | {r['rho']['dev_impostor']:.3f} |",
              f"| test | {r['rho']['test_genuine']:.3f} | {r['rho']['test_impostor']:.3f} |", "",
              "## Rules on test (FRR with 0 / 1 / 2 retries, mean of 20 virtual-user pairings)", "",
              f"Thresholds chosen on dev for vault FAR {TARGET_VAULT:g} / {MARGIN} (margin), reported on test. "
              f"kappa (joint / product of the eyes, dev) = {r['kappa_eyes']:.1f}.", "",
              "| Rule | Vault FAR | FAR, palm fully spoofed (per attempt) | FRR 0 / 1 / 2 retries |", "|---|---|---|---|"]
    for w in r["rows"]:
        far = f"{w['far_vault']:.1e} ({w['far_note']})" + (f", {w['far_vault_tail']:.1e} with fitted tails" if "far_vault_tail" in w else "")
        lines.append(f"| {w['rule']} | {far} | {w['spoof']:.1e} | {f(w['frr'])} |")
    c = r["chosen"]
    lines += ["", f"Chosen (spoof limit {SPOOF_MAX:g}): iris floor at FMR {c['iris_floor_fmr']:g} per eye, palm floor at FMR "
              f"{c['palm_floor_fmr']:g}, palm weight {c['w']}, tau {c['tau']:.2f}.",
              "", "## Iris pair tail: empirical joint vs product of the marginals (dev impostors)", "",
              "| x | P(sL+sR >= x) joint | independence |", "|---|---|---|"]
    for x, e, p in r["tail_check"]:
        if x % 2 == 0:
            lines.append(f"| {x:.0f} | {e:.2e} | {p:.2e} |")
    (OUT / "fusion.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
