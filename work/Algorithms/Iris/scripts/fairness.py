"""Fairness of the vault iris matcher (ArcIris) by sex and age on GMBAMU-Iris.

The client's face system failed on darker-skinned people. GMBAMU (Nigerian population, labelled
with sex and age group) is the only dataset we have with demographic labels. Scores are the
ArcIris scores already computed (results/scores/arciris/gmbamu_all.npz); threshold of the vault
(configs/recognizer.yaml, FMR 3e-5 on CASIA-Thousand dev).

    FNMR of a group  genuine pairs of persons in the group
    FMR of a group   impostor pairs with BOTH persons in the group (demographic impostors)
    95 % CI          bootstrap over persons (1000 resamples)
GMBAMU contains the same person under two folders (some even under both sexes): person pairs
where more than 20 % of the image pairs match behave like genuine pairs and are excluded from
the impostors as probable duplicates (their number is reported).

Usage (from work/Algorithms/Iris/):  python scripts/fairness.py
Writes work/Measurements/fairness/fairness_gmbamu.md and fairness_gmbamu.png.
"""

from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import yaml

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from iris_vault.paths import CONFIGS, RESULTS  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "work" / "Measurements" / "fairness"
B = 1000
rng = np.random.default_rng(11)


def age3(a):
    lo = int(a.split("-")[0]) if a else -1
    return "" if lo < 0 else ("age <= 20" if lo < 21 else ("age 21-50" if lo < 51 else "age > 50"))


def main():
    thr = float(yaml.safe_load(open(CONFIGS / "recognizer.yaml"))["threshold"])
    z = np.load(RESULTS / "scores" / "arciris" / "gmbamu_all.npz")
    man = pd.read_csv(RESULTS / "manifests" / "gmbamu.csv", dtype=str, keep_default_na=False).set_index("image_id")
    ids = z["image_ids"]
    meta = man.loc[ids]
    sex = meta["gender"].to_numpy()
    age = np.array([age3(a) for a in meta["age_group"]])
    person = meta["subject"].to_numpy()
    ok = z["status"] == 0
    i, j, g, s = z["i"][ok], z["j"][ok], z["genuine"][ok], z["score"][ok]
    # probable duplicate identities: person pairs whose impostor comparisons match more than 20 %
    pa, pb = person[i], person[j]
    key = np.where(pa < pb, pa + "|" + pb, pb + "|" + pa)
    imp_df = pd.DataFrame({"k": key[~g], "m": s[~g] < thr})
    frac = imp_df.groupby("k")["m"].mean()
    dup = set(frac[frac > 0.2].index)
    clean = g | ~np.isin(key, list(dup))
    n_fm_all = int(imp_df["m"].sum())
    i, j, g, s = i[clean], j[clean], g[clean], s[clean]

    rows = []
    for label, attr in (("sex", sex), ("age", age)):
        for grp in sorted(set(attr) - {"", "unknown"}):
            gm = g & (attr[i] == grp)
            im = ~g & (attr[i] == grp) & (attr[j] == grp)
            gs, gp = s[gm], person[i[gm]]
            fnmr = float(np.mean(gs >= thr))
            fmr = float(np.mean(s[im] < thr))
            n_imp = int(im.sum())
            # bootstrap over persons for the FNMR
            persons = np.unique(gp)
            idx = {p: np.nonzero(gp == p)[0] for p in persons}
            bs = []
            for _ in range(B):
                pick = rng.choice(persons, len(persons))
                sel = np.concatenate([idx[p] for p in pick])
                bs.append(np.mean(gs[sel] >= thr))
            lo, hi = np.percentile(bs, [2.5, 97.5])
            k = int(np.sum(s[im] < thr))
            fmr_txt = f"{fmr:.1e} ({k} of {n_imp})" if k else f"< {3 / n_imp:.1e} (0 of {n_imp})"
            rows.append(dict(attr=label, group=grp, persons=len(persons), gen=len(gs), fnmr=fnmr, lo=lo, hi=hi,
                             fmr_txt=fmr_txt, imp=n_imp))
    OUT.mkdir(parents=True, exist_ok=True)
    lines = ["# Fairness of ArcIris on GMBAMU-Iris (sex and age)", "",
             f"Threshold {thr:.4f} (vault, FMR 3e-5 on CASIA-Thousand dev). FMR within the group (both persons in it). "
             f"95 % CI of the FNMR: bootstrap over persons ({B} resamples). "
             f"Excluded as probable duplicate identities: {len(dup)} person pairs (more than 20 % of their image pairs match); "
             f"false matches before exclusion: {n_fm_all}.", "",
             "| Group | Persons | Genuine pairs | FNMR [95 % CI] | FMR within group |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['group']} | {r['persons']} | {r['gen']} | {100 * r['fnmr']:.2f} % [{100 * r['lo']:.2f}, {100 * r['hi']:.2f}] | {r['fmr_txt']} |")
    lines += ["", "GMBAMU differs from CASIA in sensor and capture, so its absolute FNMR is not the vault FNMR: "
              "only the differences between groups are read. Skin tone is not labelled in any dataset we use."]
    (OUT / "fairness_gmbamu.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))

    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    y = np.arange(len(rows))
    ax.errorbar([100 * r["fnmr"] for r in rows], y, xerr=[[100 * (r["fnmr"] - r["lo"]) for r in rows],
                                                           [100 * (r["hi"] - r["fnmr"]) for r in rows]],
                fmt="o", c="#1E2761", capsize=4)
    ax.set_yticks(y, [f"{r['group']} ({r['persons']})" for r in rows])
    ax.set_xlabel("FNMR at the vault threshold (%), 95 % CI")
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(OUT / "fairness_gmbamu.png", dpi=160)


if __name__ == "__main__":
    main()
