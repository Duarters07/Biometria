"""Phases 5-6: statistics, plots, validation against the paper, and choice of the algorithm.

Reads every score file of Phase 4 (results/scores/<algorithm>/<dataset>_<split>.npz) and writes
results/evaluation/ (git-ignored):

    comparison.csv / comparison.md   one row per algorithm x dataset x split x protocol
    operating_point.csv              threshold fixed on dev at FMR 3e-5, applied to test
    validation.md                    our CASIA-Thousand results vs the published ones (Phase 5)
    selection.md                     chosen algorithm, with the criteria of docs/00_Requirements.md (Phase 6)
    figures/det_<dataset>_<split>.png        DET curves, all algorithms on one plot
    figures/scores_<dataset>_<split>.png     genuine/impostor distributions (histogram + KDE)
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402
from scipy.stats import gaussian_kde  # noqa: E402

from ..paths import CONFIGS, RESULTS  # noqa: E402
from .metrics import ScoreSet, person_bootstrap  # noqa: E402

TARGETS = {"fnmr_at_1e-3": 1e-3, "fnmr_at_1e-4": 1e-4, "fnmr_at_3e-5": 3e-5}
VAULT_FMR = 3e-5
VAULT_FNMR_LIMIT = 0.018   # 1.80 % per eye (docs/00_Requirements.md)
PROTOCOLS = ("counted", "ignored")
OUT = RESULTS / "evaluation"


@dataclass
class Run:
    algorithm: str
    dataset: str
    split: str
    score_type: str
    sets: Dict[str, ScoreSet]
    person_i: np.ndarray
    person_j: np.ndarray
    n_persons: int
    fta_images: float      # % of images that failed extraction
    extract_s: float       # mean seconds per image (one thread)


def find_score_files() -> List[Path]:
    return sorted((RESULTS / "scores").glob("*/*.npz"))


def load_run(path: Path) -> Run:
    z = np.load(path, allow_pickle=False)
    algorithm, dataset, split = str(z["algorithm"]), str(z["dataset"]), str(z["split"])
    sets = {p: ScoreSet.from_scores(z["score"], z["status"], z["genuine"], str(z["score_type"]), p) for p in PROTOCOLS}

    manifest = pd.read_csv(RESULTS / "manifests" / f"{dataset}.csv", dtype=str, keep_default_na=False)
    subject = manifest.set_index("image_id").loc[z["image_ids"], "subject"].to_numpy()
    codes, persons = pd.factorize(subject)
    log = pd.read_csv(RESULTS / "extraction" / f"{algorithm}_{dataset}.csv", dtype=str, keep_default_na=False)
    secs = pd.to_numeric(log["seconds"], errors="coerce")
    return Run(algorithm, dataset, split, str(z["score_type"]), sets, codes[z["i"]], codes[z["j"]], len(persons),
               100.0 * float((log["status"] == "fta").mean()), float(secs.mean()) if secs.notna().any() else float("nan"))


def stats(s: ScoreSet) -> Dict[str, float]:
    out = {"eer": s.eer()}
    out.update({k: s.fnmr_at_fmr(t) for k, t in TARGETS.items()})
    return out


def confidence(n_impostor: int, target: float) -> str:
    """How well an FMR target can be measured with this many impostor pairs (rule of 3 / 30)."""
    expected = n_impostor * target
    return "not measurable" if expected < 3 else ("low" if expected < 30 else "ok")


def comparison_rows(run: Run, reps: int) -> List[dict]:
    ci = person_bootstrap(run.sets, run.person_i, run.person_j, run.n_persons, stats, reps=reps) if reps else {}
    rows = []
    for protocol, s in run.sets.items():
        st = stats(s)
        row = {"algorithm": run.algorithm, "dataset": run.dataset, "split": run.split, "protocol": protocol,
               "genuine": s.n_genuine, "impostor": s.n_impostor, "fta_images_%": round(run.fta_images, 2),
               "d_prime": round(s.decidability(), 2), "extract_s_per_img": round(run.extract_s, 2)}
        for k, v in st.items():
            row[k + "_%"] = round(100 * v, 3)
            if ci:
                lo, hi = ci[protocol][k]
                row[k + "_ci95_%"] = f"{100 * lo:.3f}-{100 * hi:.3f}"
        for k, t in TARGETS.items():
            row[k + "_confidence"] = confidence(s.n_impostor, t)
        rows.append(row)
    return rows


def operating_points(runs: List[Run]) -> pd.DataFrame:
    """Threshold fixed on dev at FMR 3e-5 (failures counted), applied to test. Datasets without a
    dev split use their own threshold (in-sample, marked)."""
    rows = []
    by_key = {(r.algorithm, r.dataset, r.split): r for r in runs}
    for r in runs:
        if r.split == "dev":
            continue
        dev = by_key.get((r.algorithm, r.dataset, "dev"))
        source = dev if dev is not None else r
        thr = source.sets["counted"].threshold_at_fmr(VAULT_FMR)
        s = r.sets["counted"]
        rows.append({"algorithm": r.algorithm, "dataset": r.dataset, "split": r.split,
                     "threshold_from": "dev" if dev is not None else "same data (in-sample)",
                     "threshold": thr, "score_type": r.score_type,
                     "fmr_%": round(100 * float(s.fmr(thr)), 4), "fnmr_%": round(100 * float(s.fnmr(thr)), 3),
                     "meets_1.80%": bool(s.fnmr(thr) <= VAULT_FNMR_LIMIT),
                     "fmr_confidence": confidence(s.n_impostor, VAULT_FMR)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- plots

def plot_det(runs: List[Run], path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, protocol in zip(axes, PROTOCOLS):
        for r in runs:
            fmr, fnmr = r.sets[protocol].det_curve()
            keep = (fmr > 0) & (fnmr > 0)
            ax.plot(fmr[keep], fnmr[keep], label=f"{r.algorithm} (EER {100 * r.sets[protocol].eer():.2f} %)")
        ax.axvline(VAULT_FMR, color="grey", ls=":", lw=1)
        ax.text(VAULT_FMR, 1.02, " FMR 3e-5", transform=ax.get_xaxis_transform(), fontsize=8, color="grey")
        ax.set_xscale("log"), ax.set_yscale("log")
        ax.set_xlabel("FMR (false match rate)")
        ax.set_title(f"failures {protocol}")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("FNMR (false non-match rate)")
    r0 = runs[0]
    fig.suptitle(f"DET - {r0.dataset} ({r0.split})")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_scores(runs: List[Run], path: Path, max_points: int = 20000) -> None:
    """Genuine and impostor score distributions (Module 5: histogram + kernel density estimate)."""
    rng = np.random.default_rng(0)
    fig, axes = plt.subplots(1, len(runs), figsize=(5 * len(runs), 4), squeeze=False)
    for ax, r in zip(axes[0], runs):
        s = r.sets["ignored"]
        sign = 1.0 if r.score_type == "distance" else -1.0
        for values, label, color in ((s.g, "genuine", "tab:green"), (s.i, "impostor", "tab:red")):
            v = sign * values[np.isfinite(values)]
            if len(v) < 2:
                continue
            ax.hist(v, bins=80, density=True, alpha=0.35, color=color, label=f"{label} (n={len(v):,})")
            sample = v if len(v) <= max_points else rng.choice(v, max_points, replace=False)
            if np.std(sample) > 0:
                x = np.linspace(v.min(), v.max(), 400)
                ax.plot(x, gaussian_kde(sample)(x), color=color)
        thr = r.sets["counted"].threshold_at_fmr(VAULT_FMR)
        if np.isfinite(thr):
            ax.axvline(sign * thr, color="black", ls="--", lw=1, label="threshold at FMR 3e-5")
        ax.set_title(f"{r.algorithm} (d' = {s.decidability():.2f})")
        ax.set_xlabel("distance" if r.score_type == "distance" else "similarity")
        ax.legend(fontsize=8)
    fig.suptitle(f"Score distributions - {runs[0].dataset} ({runs[0].split})")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


# ---------------------------------------------------------------------------- validation and choice

def validation_report(comparison: pd.DataFrame) -> str:
    ref = yaml.safe_load(open(CONFIGS / "reference_results.yaml"))
    tol = ref["tolerance"]
    lines = [f"# Validation against published results (Phase 5)", "", f"Source: {ref['source']}.",
             f"Our values: {ref['dataset']}, split {ref['split']}. Pass if |ours - paper| <= "
             f"max({int(100 * tol['relative'])} % of paper, {tol['absolute_pp']} pp).", ""]
    ours = comparison[(comparison["dataset"] == ref["dataset"]) & (comparison["split"] == ref["split"])]
    if ours.empty:
        lines.append(f"**Not available:** no scores for {ref['dataset']}/{ref['split']} yet. Run Phase 4 first.")
        return "\n".join(lines) + "\n"
    lines += ["| Algorithm | Failures | Metric | Paper % | Ours % | Pass |", "|---|---|---|---|---|---|"]
    verdict = None
    for algo, protos in ref["results"].items():
        for protocol, metrics in protos.items():
            row = ours[(ours["algorithm"] == algo) & (ours["protocol"] == protocol)]
            for metric, paper in metrics.items():
                if row.empty:
                    lines.append(f"| {algo} | {protocol} | {metric} | {paper} | - | - |")
                    continue
                mine = float(row.iloc[0][metric + "_%"])
                ok = abs(mine - paper) <= max(tol["relative"] * paper, tol["absolute_pp"])
                lines.append(f"| {algo} | {protocol} | {metric} | {paper} | {mine:.2f} | {'yes' if ok else 'NO'} |")
                if algo == ref["validated_algorithm"]:
                    verdict = ok if verdict is None else (verdict and ok)
    lines += ["", f"**Verdict ({ref['validated_algorithm']}):** " + (
        "not available" if verdict is None else ("PASS - our evaluation reproduces the paper" if verdict
                                                 else "FAIL - investigate our pipeline before trusting the comparison"))]
    return "\n".join(lines) + "\n"


def ranking(op: pd.DataFrame, comparison: pd.DataFrame) -> pd.DataFrame:
    """Candidates on CASIA-Thousand test ordered by the criteria of docs/00_Requirements.md
    (first row = chosen). Empty when CASIA-Thousand results are not available."""
    if op.empty:
        return op
    main = op[(op["dataset"] == "casia_thousand") & (op["split"] == "test")]
    if main.empty:
        return main
    main = main.merge(comparison[(comparison["protocol"] == "counted")][["algorithm", "dataset", "split", "fta_images_%", "extract_s_per_img"]],
                      on=["algorithm", "dataset", "split"], how="left")
    return main.sort_values(["meets_1.80%", "fnmr_%", "fta_images_%", "extract_s_per_img"],
                            ascending=[False, True, True, True]).reset_index(drop=True)


def selection_report(op: pd.DataFrame, comparison: pd.DataFrame) -> str:
    lines = ["# Choice of the algorithm (Phase 6)", "",
             "Criteria (docs/00_Requirements.md), on CASIA-Thousand test with failures counted and the "
             "threshold fixed on dev at FMR 3e-5:", "",
             "1. FNMR <= 1.80 % per eye; among those, the lowest wins.",
             "2. If none passes, the lowest FNMR wins and the gap to 1.80 % is reported.",
             "3. Tie-breakers: lower FTA, consistent results on the other datasets, shorter time.", ""]
    main = ranking(op, comparison)
    if main.empty:
        lines.append("**Not available:** CASIA-Thousand dev/test scores are missing. Run Phase 4 first.")
        return "\n".join(lines) + "\n"
    lines += ["| Algorithm | FNMR % (test) | FMR % (test) | Meets 1.80 % | FTA images % | s/img |", "|---|---|---|---|---|---|"]
    for _, r in main.iterrows():
        lines.append(f"| {r['algorithm']} | {r['fnmr_%']:.3f} | {r['fmr_%']:.4f} | {'yes' if r['meets_1.80%'] else 'no'} "
                     f"| {r['fta_images_%']:.2f} | {r['extract_s_per_img']:.2f} |")
    best = main.iloc[0]
    gap = "" if best["meets_1.80%"] else f" It does not meet the 1.80 % limit (gap {best['fnmr_%'] - 1.8:.2f} pp): Report 2 must revisit the vault operating point."
    lines += ["", f"**Chosen: {best['algorithm']}** with threshold {best['threshold']:.6g} ({best['score_type']}).{gap}",
              "", "Apply it to the ready-to-use recognizer with: `python scripts/set_recognizer.py`"]
    return "\n".join(lines) + "\n"


def to_markdown(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(out) + "\n"


def evaluate(reps: int = 100, datasets: Optional[List[str]] = None) -> Dict[str, Path]:
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    runs = [load_run(p) for p in find_score_files()]
    if datasets:
        runs = [r for r in runs if r.dataset in datasets]
    if not runs:
        raise SystemExit("No score files found. Run Phase 4: python scripts/run_experiments.py")

    rows = []
    for r in runs:
        rows += comparison_rows(r, reps)
    comparison = pd.DataFrame(rows).sort_values(["dataset", "split", "protocol", "algorithm"])
    comparison.to_csv(OUT / "comparison.csv", index=False)
    show = ["algorithm", "dataset", "split", "protocol", "fta_images_%", "eer_%", "fnmr_at_1e-3_%",
            "fnmr_at_1e-4_%", "fnmr_at_3e-5_%", "fnmr_at_3e-5_confidence", "d_prime"]
    (OUT / "comparison.md").write_text("# Comparison of the iris algorithms\n\n" + to_markdown(comparison[show]))

    op = operating_points(runs)
    op.to_csv(OUT / "operating_point.csv", index=False)

    groups = {}
    for r in runs:
        groups.setdefault((r.dataset, r.split), []).append(r)
    for (dataset, split), group in groups.items():
        group = sorted(group, key=lambda r: r.algorithm)
        plot_det(group, OUT / "figures" / f"det_{dataset}_{split}.png")
        plot_scores(group, OUT / "figures" / f"scores_{dataset}_{split}.png")

    (OUT / "validation.md").write_text(validation_report(comparison))
    (OUT / "selection.md").write_text(selection_report(op, comparison))
    return {"comparison": OUT / "comparison.md", "validation": OUT / "validation.md", "selection": OUT / "selection.md"}
