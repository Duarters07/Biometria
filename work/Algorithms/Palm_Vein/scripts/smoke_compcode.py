"""Check the CompCode adapter without any dataset, on synthetic vein-like images.

Each synthetic "hand" is a fixed set of smooth dark curves (veins) on a bright, unevenly lit
background. Every sample of the same hand redraws the same curves with a random shift (+-8 px),
a small rotation (+-3 deg), new lighting and noise. The script checks that CompCode runs through
the registry, that genuine and impostor scores separate, that the 3-bit code gives Hamming =
angular distance, and how long it takes. LBP runs on the same images for comparison.
It says NOTHING about accuracy on real palm veins.

Usage (from work/Algorithms/Palm_Vein/, environment active):
    python scripts/smoke_compcode.py               # 60 hands x 6 images, about 1 minute

Result on 2026-11-23 (60 x 6): compcode EER 0.11 %, d' 5.15, impostor mean 0.458;
lbp EER 1.67 %, d' 4.16.
"""

import argparse
import time

import cv2
import numpy as np

from palm_vault.algorithms.compcode import _BITS
from palm_vault.algorithms.registry import get_algorithm
from palm_vault.evaluation.metrics import ScoreSet

SIZE = 150


def make_hand(rng):
    curves = []
    for _ in range(rng.integers(5, 9)):
        x0, y0 = rng.uniform(10, SIZE - 10, 2)
        ang = rng.uniform(0, np.pi)
        t = np.linspace(-0.5, 0.5, 60) * rng.uniform(60, 160)
        bend = rng.uniform(-0.02, 0.02)
        xs = x0 + t * np.cos(ang) - bend * t ** 2 * np.sin(ang)
        ys = y0 + t * np.sin(ang) + bend * t ** 2 * np.cos(ang)
        curves.append((np.stack([xs, ys], 1), int(rng.integers(3, 7))))
    return curves


def render(curves, rng):
    img = np.full((SIZE, SIZE), 170.0)
    gx, gy = np.meshgrid(np.linspace(-1, 1, SIZE), np.linspace(-1, 1, SIZE))
    img += 30 * (rng.uniform(-1, 1) * gx + rng.uniform(-1, 1) * gy)
    veins = np.zeros((SIZE, SIZE), np.uint8)
    m = cv2.getRotationMatrix2D((SIZE / 2, SIZE / 2), rng.uniform(-3, 3), 1.0)
    m[:, 2] += rng.uniform(-8, 8, 2)
    for pts, thick in curves:
        p = (np.c_[pts, np.ones(len(pts))] @ m.T).astype(np.int32)
        cv2.polylines(veins, [p], False, 255, thick, lineType=cv2.LINE_AA)
    img -= 0.35 * cv2.GaussianBlur(veins.astype(float), (0, 0), 2.0)
    img += rng.normal(0, 6, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hands", type=int, default=60)
    ap.add_argument("--per-hand", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    hands = [make_hand(rng) for _ in range(args.hands)]
    images = [(h, render(hands[h], rng)) for h in range(args.hands) for _ in range(args.per_hand)]
    labels = np.array([h for h, _ in images])
    i, j = np.triu_indices(len(images), 1)
    gen = labels[i] == labels[j]

    ang = np.array([[min(abs(a - b), 6 - abs(a - b)) for b in range(6)] for a in range(6)])
    ham = (_BITS[:, None, :] != _BITS[None, :, :]).sum(-1)
    assert (ang == ham).all(), "3-bit code: Hamming distance must equal angular distance"
    print("[OK] 3-bit code: Hamming distance == angular distance")

    for name in ("compcode", "lbp"):
        algo = get_algorithm(name)
        t0 = time.perf_counter()
        tpl = [algo.extract(img, "left") for _, img in images]
        t_ext = (time.perf_counter() - t0) / len(tpl)
        t0 = time.perf_counter()
        scores = np.array([algo.compare(tpl[a], tpl[b]) for a, b in zip(i, j)])
        t_cmp = (time.perf_counter() - t0) / len(scores)
        s = ScoreSet.from_scores(scores, np.zeros(len(scores), np.uint8), gen, algo.score_type, "counted")
        print(f"\n== {name}: {gen.sum()} genuine, {(~gen).sum()} impostor pairs")
        print(f"extract {1000 * t_ext:.1f} ms/image, compare {1000 * t_cmp:.2f} ms/pair, NaN scores {int(np.isnan(scores).sum())}")
        print(f"genuine mean {np.nanmean(scores[gen]):.3f} (sd {np.nanstd(scores[gen]):.3f}), "
              f"impostor mean {np.nanmean(scores[~gen]):.3f} (sd {np.nanstd(scores[~gen]):.3f})")
        print(f"EER {100 * s.eer():.2f} %, d' {s.decidability():.2f}")
        if name == "compcode":
            assert algo.compare(tpl[0], tpl[0]) == 0.0, "a template must be at distance 0 from itself"
            assert s.decidability() > 2, "genuine and impostor scores do not separate"
            print("[OK] compcode runs, self-distance 0, genuine and impostor separate")


if __name__ == "__main__":
    main()
