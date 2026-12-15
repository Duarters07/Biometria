"""CompCode on our own RD920 images: ROI extraction + scores against the PolyU-calibrated thresholds.

For every RD920 frame (work/Measurements/images/palm_rd920/palm_<code>[_<session>]_<condition>_<L|R>_<k>.bmp,
e.g. palm_P03_free_L_2.bmp from the pilot or palm_P12_s1_guided_L_3.bmp from rd920_capture.py):
    frame -> palm ROI 128 x 128 (palm_vault.roi_rd920) -> CompCode template -> all pairwise distances.

Pairs:
    genuine     same volunteer, same hand, different frames
    other palm  different volunteer, or same volunteer and the other hand (left and right vein
                patterns are unrelated, so these pairs behave like impostors)
The genuine pairs across sessions and the impostor pairs between different persons are also
reported alone: they are the ones that matter for a door. With no false match among N pairs the
95 % upper bound of the FMR is 3 / N (rule of three).
With --rotation-search, each pair is also compared with the probe ROI re-cut at +-5, 10, 15 degrees
and the best distance is kept. This also gives an impostor more chances, so these pairs are judged
with the thresholds of configs/rotation_search.yaml (same search on PolyU NIR dev,
scripts/calibrate_rotation.py).
Thresholds: configs/recognizer.yaml (suite FMR 8.3e-6, vault FMR 1e-4, fixed on PolyU NIR dev).
Codes that belong to the same person are merged with --same-person (the 2026-11-25 pilot used
P01-P04 for one volunteer).

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/rd920_eval.py --same-person P01,P02,P03,P04 --rotation-search
    python scripts/rd920_eval.py --same-person P01,P02,P03,P04 --roi centroid   # first ROI, for comparison
Writes work/Measurements/palm_rd920/compcode_rd920.md and compcode_rd920_scores.png (no images of
people; "_centroid" is added to the names with --roi centroid); the ROI check sheet goes to
work/Measurements/images/ (ignored by git).
"""

import argparse
import itertools
import re
from pathlib import Path

import cv2
import matplotlib
import numpy as np
import yaml

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from palm_vault.paths import CONFIGS, RESULTS  # noqa: E402
from palm_vault.recognizer import PalmRecognizer  # noqa: E402
from palm_vault.roi_rd920 import RoiError, extract_roi  # noqa: E402

ANGLES = (-15, -10, -5, 5, 10, 15)


def recut(img, info, dang):
    """ROI of the same frame with the rotation changed by dang degrees."""
    cx, cy = info.center
    rot = cv2.getRotationMatrix2D((float(cx), float(cy)), info.angle_deg + dang, 1.0)
    up = cv2.warpAffine(img, rot, (img.shape[1], img.shape[0]))
    s = info.side
    return cv2.resize(up[cy - s // 2:cy - s // 2 + s, cx - s // 2:cx - s // 2 + s], (128, 128), interpolation=cv2.INTER_AREA)

ROOT = Path(__file__).resolve().parents[4]
IMAGES = ROOT / "work" / "Measurements" / "images" / "palm_rd920"
OUT = ROOT / "work" / "Measurements" / "palm_rd920"
NAME = re.compile(r"palm_(P\d+)_(?:(s\d+)_)?([a-z0-9-]+)_([LR])_(\d+)(_fail)?\.bmp$")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", type=Path, default=IMAGES)
    ap.add_argument("--rotation-search", action="store_true")
    ap.add_argument("--roi", choices=["valleys", "centroid"], default="valleys", help="ROI method (palm_vault.roi_rd920)")
    ap.add_argument("--same-person", default="", help="comma-separated codes of one volunteer, e.g. P01,P02")
    a = ap.parse_args()
    alias = {c: "V1" for c in a.same_person.split(",") if c}

    cfg = yaml.safe_load(open(CONFIGS / "recognizer.yaml"))
    thr = {z: float(cfg["thresholds"][z]) for z in ("suite", "vault")}
    rot_cfg = CONFIGS / "rotation_search.yaml"
    thr_r = ({z: float(v) for z, v in yaml.safe_load(open(rot_cfg))["thresholds"].items()}
             if rot_cfg.exists() else None)
    rec = PalmRecognizer(zone="suite")

    items, fails, sheet = [], [], []
    for f in sorted(a.images.glob("*.bmp")):
        m = NAME.search(f.name)
        if not m:
            continue
        code, session, cond, side, _, failed = m.groups()
        if failed:
            fails.append((f.name, "capture failed (out of range)"))
            continue
        img = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
        try:
            roi, info = extract_roi(img, method=a.roi)
        except RoiError as e:
            fails.append((f.name, e.reason))
            continue
        hand = "left" if side == "L" else "right"
        items.append(dict(name=f.name, person=alias.get(code, code), session=session or "s1", cond=cond, side=side,
                          tpl=rec.enroll(roi, hand), angle=info.angle_deg,
                          rots=[rec.enroll(recut(img, info, d), hand) for d in ANGLES] if a.rotation_search else []))
        sheet.append(roi)

    gen, oth, gen_r, oth_r = [], [], [], []
    for x, y in itertools.combinations(items, 2):
        d = float(rec._algo.compare(x["tpl"], y["tpl"]))
        same = x["person"] == y["person"] and x["side"] == y["side"]
        (gen if same else oth).append((d, x, y))
        if a.rotation_search:
            dr = min([d] + [float(rec._algo.compare(x["tpl"], r)) for r in y["rots"]])
            (gen_r if same else oth_r).append(dr)
    g = np.array([d for d, _, _ in gen])
    o = np.array([d for d, _, _ in oth])

    # PolyU NIR test, for reference
    z = np.load(RESULTS / "scores" / "compcode" / "polyu_nir_test.npz", allow_pickle=False)
    ok = z["status"] == 0
    pg, pi = z["score"][ok & z["genuine"]], z["score"][ok & ~z["genuine"]]

    # figure: one without the rotation search (Report 2 thresholds) and, with --rotation-search,
    # one with the search and the thresholds recalibrated for it (the final operating point)
    def score_figure(g_, o_, thr_, path, search):
        fig, ax = plt.subplots(figsize=(8, 3.6))
        bins = np.linspace(0.15, 0.55, 81)
        ref = " (no search)" if search else ""
        ax.hist(pi, bins=bins, density=True, color="#c0392b", alpha=0.25, label=f"PolyU impostors{ref}")
        ax.hist(pg, bins=bins, density=True, color="#2e8b57", alpha=0.25, label=f"PolyU genuine{ref}")
        tag = ", rotation search" if search else ""
        ax.hist(o_, bins=bins, density=True, histtype="step", lw=2, color="#c0392b",
                label=f"RD920 other palm ({len(o_)}{tag})")
        ax.hist(g_, bins=bins, density=True, histtype="step", lw=2, color="#1e2761",
                label=f"RD920 genuine ({len(g_)}{tag})")
        for zname, ls in (("suite", "--"), ("vault", ":")):
            ax.axvline(thr_[zname], color="black", ls=ls, lw=1.2, label=f"{zname} threshold {thr_[zname]:.3f}")
        ax.set_xlabel("CompCode distance (lower = more similar)")
        ax.set_ylabel("density")
        ax.legend(fontsize=7, frameon=False, loc="upper left")
        plt.tight_layout()
        plt.savefig(path, dpi=180)
        plt.close(fig)

    OUT.mkdir(parents=True, exist_ok=True)
    suffix = "" if a.roi == "valleys" else "_" + a.roi
    score_figure(g, o, thr, OUT / f"compcode_rd920_scores{suffix}.png", search=False)
    if a.rotation_search and thr_r:
        score_figure(np.array(gen_r), np.array(oth_r), thr_r,
                     OUT / f"compcode_rd920_scores{suffix}_rotation.png", search=True)

    # ROI sheet (images of people: ignored folder)
    if sheet:
        rows = [np.hstack(sheet[i:i + 10] + [np.zeros_like(sheet[0])] * (10 - len(sheet[i:i + 10])))
                for i in range(0, len(sheet), 10)]
        cv2.imwrite(str(a.images.parent / f"rd920_roi_sheet{suffix}.png"), np.vstack(rows))

    def fnmr(t):
        return 100.0 * float(np.mean(g >= t)) if len(g) else float("nan")

    def fmr(t):
        return 100.0 * float(np.mean(o < t)) if len(o) else float("nan")

    lines = [
        "# CompCode on RD920 images",
        "",
        f"Frames: {len(items)} with a ROI, {len(fails)} without. Volunteers: {len({i['person'] for i in items})}. "
        f"ROI method: {a.roi}. Thresholds from configs/recognizer.yaml (PolyU NIR dev).",
        "",
        "| Pairs | Count | Mean | Min | Max | Accepted at suite threshold | Accepted at vault threshold |",
        "|---|---|---|---|---|---|---|",
        f"| Genuine (same hand) | {len(g)} | {g.mean():.3f} | {g.min():.3f} | {g.max():.3f} | "
        f"{100 - fnmr(thr['suite']):.1f} % (FNMR {fnmr(thr['suite']):.1f} %) | {100 - fnmr(thr['vault']):.1f} % (FNMR {fnmr(thr['vault']):.1f} %) |",
        f"| Other palm | {len(o)} | {o.mean():.3f} | {o.min():.3f} | {o.max():.3f} | "
        f"{fmr(thr['suite']):.2f} % (FMR) | {fmr(thr['vault']):.2f} % (FMR) |",
        f"| PolyU genuine (ref.) | {len(pg)} | {pg.mean():.3f} | {pg.min():.3f} | {pg.max():.3f} | | |",
        f"| PolyU impostors (ref.) | {len(pi)} | {pi.mean():.3f} | {pi.min():.3f} | {pi.max():.3f} | | |",
        "",
        "Genuine FNMR by condition pair (same hand):",
        "",
        "| Conditions | Pairs | Mean distance | FNMR suite | FNMR vault |",
        "|---|---|---|---|---|",
    ]
    by = {}
    for d, x, y in gen:
        by.setdefault(" / ".join(sorted((x["cond"], y["cond"]))), []).append(d)
    for k, v in sorted(by.items()):
        v = np.array(v)
        lines.append(f"| {k} | {len(v)} | {v.mean():.3f} | {100 * np.mean(v >= thr['suite']):.1f} % | {100 * np.mean(v >= thr['vault']):.1f} % |")
    def row(label, v, kind):
        v = np.array(v)
        if not len(v):
            return f"| {label} | 0 | | | |"
        if kind == "gen":
            cells = [f"{100 * np.mean(v >= thr[z]):.1f} %" for z in ("suite", "vault")]
        else:
            cells = []
            for z in ("suite", "vault"):
                k = int(np.sum(v < thr[z]))
                cells.append(f"{k} of {len(v)}" + (f" (FMR < {100 * 3 / len(v):.2g} %)" if k == 0 else f" ({100 * k / len(v):.2g} %)"))
        return f"| {label} | {len(v)} | {v.mean():.3f} | {cells[0]} | {cells[1]} |"

    g_cross = [d for d, x, y in gen if x["session"] != y["session"]]
    o_pers = [d for d, x, y in oth if x["person"] != y["person"]]
    o_hand = [d for d, x, y in oth if x["person"] == y["person"]]
    lines += ["", "Pairs that matter for a door (FNMR for genuine, false matches for impostors):", "",
              "| Pairs | Count | Mean | Suite | Vault |", "|---|---|---|---|---|",
              row("Genuine, different sessions", g_cross, "gen"),
              row("Impostor, different persons", o_pers, "imp"),
              row("Other hand, same person", o_hand, "imp")]
    if a.rotation_search:
        gr, orr = np.array(gen_r), np.array(oth_r)
        tr, note = (thr_r, "thresholds recalibrated on PolyU NIR dev, configs/rotation_search.yaml") if thr_r \
            else (thr, "threshold NOT recalibrated, run scripts/calibrate_rotation.py")
        lines += ["", f"With a rotation search of +-15 degrees ({note}: "
                  f"suite {tr['suite']:.4f}, vault {tr['vault']:.4f}):", "",
                  "| Pairs | Mean | Min | FNMR / FMR suite | FNMR / FMR vault |", "|---|---|---|---|---|",
                  f"| Genuine | {gr.mean():.3f} | {gr.min():.3f} | {100 * np.mean(gr >= tr['suite']):.1f} % | {100 * np.mean(gr >= tr['vault']):.1f} % |",
                  f"| Other palm | {orr.mean():.3f} | {orr.min():.3f} | {100 * np.mean(orr < tr['suite']):.2f} % | {100 * np.mean(orr < tr['vault']):.2f} % |"]
    if fails:
        lines += ["", "Frames without a ROI: " + ", ".join(f"{n} ({r})" for n, r in fails)]
    lines += ["", "Other-palm pairs are few and come from few people: the FMR here is indicative only;",
              "the FMR at 8.3e-6 can only be measured on PolyU."]
    (OUT / f"compcode_rd920{suffix}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n[OK] {OUT / f'compcode_rd920{suffix}.md'}")


if __name__ == "__main__":
    main()
