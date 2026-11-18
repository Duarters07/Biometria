"""Phase 0 check: every algorithm extracts and compares the sample images of the CVRL repository.

The samples (synthetic1-3.png) are three different synthetic identities. For each one we also
build a slightly altered copy (small shift + noise), which plays the role of a second capture
of the same eye. Expected, for every algorithm:
    same image          -> score far below the impostors (about 0)
    altered copy        -> clearly lower score than
    other identities    -> impostor scores

Each algorithm runs in its own process (the CVRL methods cannot share one).

Usage (from work/Algorithms/Iris/):
    python scripts/check_algorithms.py                 # all algorithms
    python scripts/check_algorithms.py --only arciris  # one algorithm
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "third_party/OpenSourceIrisRecognition/methods/HDBIF/Python/data"


def altered(img: np.ndarray, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    shifted = np.roll(img, (2, 3), axis=(0, 1)).astype(np.float32)
    return np.clip(shifted + rng.normal(0, 4, img.shape), 0, 255).astype(np.uint8)


def check_one(name: str) -> dict:
    from iris_vault.algorithms.base import ExtractionFailure, load_gray
    from iris_vault.algorithms.registry import get_algorithm

    t0 = time.perf_counter()
    algo = get_algorithm(name)
    load_s = time.perf_counter() - t0

    images = {}
    for p in sorted(SAMPLES.glob("*.png")):
        img = load_gray(p)
        images[p.stem] = img
        images[p.stem + "_alt"] = altered(img, seed=len(images))

    templates, failures, times = {}, {}, []
    for key, img in images.items():
        t0 = time.perf_counter()
        try:
            templates[key] = algo.extract(img, "left", image_id=key)
        except ExtractionFailure as e:
            failures[key] = e.reason
        times.append(time.perf_counter() - t0)

    ids = [k for k in templates if not k.endswith("_alt")]
    same, genuine, impostor = [], [], []
    for i, a in enumerate(ids):
        same.append(algo.compare(templates[a], templates[a]))
        if a + "_alt" in templates:
            genuine.append(algo.compare(templates[a], templates[a + "_alt"]))
        for b in ids[i + 1:]:
            impostor.append(algo.compare(templates[a], templates[b]))

    # "Same image" is not exactly 0 for every algorithm (open-iris normalises the Hamming distance,
    # ArcIris takes acos of a cosine rounded near 1), so require it to be far below the impostors.
    ok = (
        not failures
        and genuine and impostor
        and max(same) < min(impostor) / 10
        and max(genuine) < min(impostor)
    )
    return {
        "algorithm": name,
        "score_type": algo.score_type,
        "load_s": round(load_s, 1),
        "extract_s_per_image": round(float(np.mean(times)), 3),
        "failures": failures,
        "same": [round(s, 4) for s in same],
        "genuine": [round(s, 4) for s in genuine],
        "impostor": [round(s, 4) for s in impostor],
        "ok": bool(ok),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="run a single algorithm in this process")
    args = ap.parse_args()

    if args.only:
        print(json.dumps(check_one(args.only)))
        return

    from iris_vault.algorithms.registry import available

    all_ok = True
    for name in available():
        proc = subprocess.run([sys.executable, __file__, "--only", name], capture_output=True, text=True)
        lines = [l for l in proc.stdout.splitlines() if l.startswith("{")]
        if proc.returncode != 0 or not lines:
            all_ok = False
            print(f"[FAIL] {name}: process error\n{proc.stderr[-2000:]}")
            continue
        r = json.loads(lines[-1])
        all_ok &= r["ok"]
        print(f"[{'OK' if r['ok'] else 'FAIL'}] {name} ({r['score_type']}) "
              f"load {r['load_s']} s, extract {r['extract_s_per_image']} s/img, failures {r['failures'] or 'none'}")
        print(f"      same image {r['same']}  altered copy {r['genuine']}  other identities {r['impostor']}")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
