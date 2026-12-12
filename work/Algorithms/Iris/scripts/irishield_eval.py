"""ArcIris on our own IriShield MK 2120U images, against the thresholds calibrated on CASIA-Thousand.

For every image iris_<code>_<session>_<condition>_<L|R>_<k>.bmp (named by acq_logger.py --watch):
    image -> ArcIris template (a quality_check failure counts as FTA) -> all pairwise distances.

Pairs:
    genuine            same person, same eye, different images (across sessions reported alone)
    impostor           different persons, same eye side
    other eye          same person, left against right (unrelated patterns, behave like impostors)
With no false match among N impostor pairs the 95 % upper bound of the FMR is 3 / N (rule of three).
Threshold: configs/recognizer.yaml (one eye at FMR 3e-5, CASIA-Thousand dev).

Usage (from work/Algorithms/Iris/):
    python scripts/irishield_eval.py --images ../../../iris
Writes work/Measurements/iris_irishield/arciris_irishield.md and arciris_irishield_scores.png (no
images of people); the segmentation check sheet goes to work/Measurements/images/ (ignored by git).
"""

import argparse
import itertools
import re
from collections import defaultdict
from pathlib import Path

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from iris_vault.algorithms.base import ExtractionFailure  # noqa: E402
from iris_vault.paths import RESULTS  # noqa: E402
from iris_vault.recognizer import EnrollmentError, IrisRecognizer  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "work" / "Measurements" / "iris_irishield"
SHEET = ROOT / "work" / "Measurements" / "images" / "irishield_segmentation_sheet.png"
NAME = re.compile(r"iris_(P\d+)_(s\d+)_([a-z0-9-]+)_([LR])_(\d+)\.bmp$", re.I)


def circles(rec, img):
    """Pupil and iris circles found by ArcIris (for the check sheet), or None."""
    from PIL import Image
    try:
        r = rec._algo.rec
        im = r.fix_image(Image.fromarray(img, "L"))
        p, i = r.circApprox(im)
        sx, sy = img.shape[1] / im.size[0], img.shape[0] / im.size[1]
        return [(float(c[0]) * sx, float(c[1]) * sy, float(c[2]) * sx) for c in (p, i)]
    except Exception:  # noqa: BLE001
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", type=Path, required=True, help="folder with iris_P*_s*_*.bmp")
    a = ap.parse_args()

    rec = IrisRecognizer()
    thr = rec.threshold
    items, fails, tiles = [], [], []
    for f in sorted(a.images.glob("*.bmp")):
        m = NAME.search(f.name)
        if not m:
            continue
        code, session, cond, side, _ = m.groups()
        img = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
        eye = "left" if side.upper() == "L" else "right"
        ok = True
        try:
            tpl = rec.enroll(img, eye)
            items.append(dict(name=f.name, person=code.upper(), session=session.lower(), cond=cond, side=side.upper(), tpl=tpl))
        except (EnrollmentError, ExtractionFailure) as e:
            fails.append((f.name, cond, getattr(e, "reason", str(e))))
            ok = False
        view = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        c = circles(rec, img)
        if c:
            for (x, y, r), col in zip(c, ((0, 0, 255), (0, 255, 0))):
                cv2.circle(view, (int(x), int(y)), int(r), col, 2)
        cv2.putText(view, f.stem[5:] + ("" if ok else " FTA"), (5, 25), 0, 0.7, (0, 255, 255) if ok else (0, 0, 255), 2)
        tiles.append(cv2.resize(view, (320, 240)))

    gen, imp, oth = [], [], []
    for x, y in itertools.combinations(items, 2):
        d = float(rec.compare(x["tpl"], y["tpl"]))
        if x["person"] == y["person"]:
            (gen if x["side"] == y["side"] else oth).append((d, x, y))
        elif x["side"] == y["side"]:
            imp.append((d, x, y))
    g = np.array([d for d, _, _ in gen])
    i = np.array([d for d, _, _ in imp])
    o = np.array([d for d, _, _ in oth])

    # reference: CASIA-Thousand test
    z = np.load(RESULTS / "scores" / "arciris" / "casia_thousand_test.npz", allow_pickle=False)
    ok = z["status"] == 0
    cg, ci = z["score"][ok & z["genuine"]], z["score"][ok & ~z["genuine"]]

    OUT.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 3.6))
    bins = np.linspace(0, np.pi / 2 + 0.3, 90)
    ax.hist(ci, bins=bins, density=True, color="#c0392b", alpha=0.25, label="CASIA impostors")
    ax.hist(cg, bins=bins, density=True, color="#2e8b57", alpha=0.25, label="CASIA genuine")
    if len(i):
        ax.hist(i, bins=bins, density=True, histtype="step", lw=2, color="#c0392b", label=f"IriShield impostors ({len(i)})")
    if len(g):
        ax.hist(g, bins=bins, density=True, histtype="step", lw=2, color="#1e2761", label=f"IriShield genuine ({len(g)})")
    ax.axvline(thr, color="black", ls="--", lw=1.2, label=f"threshold {thr:.3f} (FMR 3e-5 per eye)")
    ax.set_xlabel("ArcIris angular distance (lower = more similar)")
    ax.set_ylabel("density")
    ax.legend(fontsize=7, frameon=False, loc="upper left")
    plt.tight_layout()
    plt.savefig(OUT / "arciris_irishield_scores.png", dpi=180)

    if tiles:
        rows = [np.hstack(tiles[k:k + 6] + [np.zeros_like(tiles[0])] * (6 - len(tiles[k:k + 6])))
                for k in range(0, len(tiles), 6)]
        SHEET.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(SHEET), np.vstack(rows))

    def fnmr(v):
        return f"{100 * np.mean(v >= thr):.1f} %" if len(v) else "-"

    def false_matches(v):
        if not len(v):
            return "-"
        k = int(np.sum(v < thr))
        return f"{k} of {len(v)}" + (f" (FMR < {100 * 3 / len(v):.2g} %)" if k == 0 else f" ({100 * k / len(v):.2g} %)")

    n_all = len(items) + len(fails)
    persons = sorted({x["person"] for x in items})
    lines = [
        "# ArcIris on IriShield MK 2120U images",
        "",
        f"Images: {n_all}, persons: {len(persons)} ({', '.join(persons)}). "
        f"Threshold {thr:.4f} from configs/recognizer.yaml (CASIA-Thousand dev, FMR 3e-5 per eye).",
        "",
        "| Pairs | Count | Mean | Min | Max | Result at the threshold |",
        "|---|---|---|---|---|---|",
    ]
    for label, v, kind in (("Genuine (same eye)", g, "g"), ("Impostor (other person, same eye side)", i, "i"),
                           ("Other eye, same person", o, "i")):
        if len(v):
            res = f"FNMR {fnmr(v)}" if kind == "g" else false_matches(v)
            lines.append(f"| {label} | {len(v)} | {v.mean():.3f} | {v.min():.3f} | {v.max():.3f} | {res} |")
        else:
            lines.append(f"| {label} | 0 | | | | |")
    lines += [f"| CASIA genuine (ref.) | {len(cg)} | {cg.mean():.3f} | {cg.min():.3f} | {cg.max():.3f} | FNMR {fnmr(cg)} |",
              f"| CASIA impostors (ref.) | {len(ci)} | {ci.mean():.3f} | {ci.min():.3f} | {ci.max():.3f} | |",
              "", "By condition (images, FTA, genuine pairs within the condition):", "",
              "| Condition | Persons | Images | FTA | Genuine pairs | FNMR |", "|---|---|---|---|---|---|"]
    by_img, by_fail, by_gen, by_pers = defaultdict(int), defaultdict(int), defaultdict(list), defaultdict(set)
    for x in items:
        by_img[x["cond"]] += 1
        by_pers[x["cond"]].add(x["person"])
    for name, cond, _ in fails:
        by_img[cond] += 1
        by_fail[cond] += 1
        by_pers[cond].add(NAME.search(name).group(1).upper())
    for d, x, y in gen:
        if x["cond"] == y["cond"]:
            by_gen[x["cond"]].append(d)
    for cond in sorted(by_img):
        v = np.array(by_gen[cond])
        lines.append(f"| {cond} | {len(by_pers[cond])} | {by_img[cond]} | {by_fail[cond]} | {len(v)} | {fnmr(v)} |")
    by_pair = defaultdict(list)
    for d, x, y in gen:
        by_pair[" / ".join(sorted((x["cond"], y["cond"])))].append(d)
    lines += ["", "Genuine pairs by condition pair (enrolled in one, presented in the other):", "",
              "| Conditions | Pairs | Mean distance | FNMR |", "|---|---|---|---|"]
    for k, v in sorted(by_pair.items()):
        v = np.array(v)
        lines.append(f"| {k} | {len(v)} | {v.mean():.3f} | {fnmr(v)} |")
    cross = np.array([d for d, x, y in gen if x["session"] != y["session"]])
    lines += ["", f"Genuine pairs across sessions: {len(cross)}" + (f", FNMR {fnmr(cross)}." if len(cross) else " (one session so far).")]
    if fails:
        lines += ["", "Failures to acquire: " + ", ".join(f"{n} ({r})" for n, _, r in fails)]
    lines += ["", "Few persons: the FMR here is indicative only; FMR 3e-5 can only be measured on CASIA-Thousand."]
    (OUT / "arciris_irishield.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n[OK] {OUT / 'arciris_irishield.md'}")


if __name__ == "__main__":
    main()
