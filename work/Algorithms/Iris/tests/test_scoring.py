"""Tests for extraction and scoring (Phase 4). Run from work/Algorithms/Iris/: pytest -q"""

import subprocess
import sys

import numpy as np
import pytest

from iris_vault.paths import RESULTS, ROOT
from iris_vault.scoring.compare import COMPARE_FAILED, FTA, OK, sanity


def test_thread_limit_keeps_open_iris_importable():
    # Regression: replacing ort.InferenceSession by a function broke open-iris (pydantic field type)
    code = ("from iris_vault.runtime import limit_threads; limit_threads(1); "
            "import onnxruntime as ort, iris; print(issubclass(ort.InferenceSession, object), ort.InferenceSession.__name__)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-1500:]
    assert r.stdout.split()[-1] == "LimitedSession"


def fake_scores(path, score, status, genuine, score_type="distance"):
    n = len(score)
    np.savez(path, score=np.array(score, np.float32), status=np.array(status, np.uint8),
             genuine=np.array(genuine, bool), i=np.zeros(n, np.int32), j=np.ones(n, np.int32),
             image_ids=np.array(["a", "b"]), algorithm="x", dataset="d", split="all",
             score_type=score_type, pairs_hash="h")
    return path


def test_sanity_distance(tmp_path):
    p = fake_scores(tmp_path / "s.npz",
                    score=[0.1, 0.2, 0.15, 0.45, 0.5, 0.12, np.nan, np.nan],
                    status=[OK, OK, OK, OK, OK, OK, FTA, COMPARE_FAILED],
                    genuine=[1, 1, 1, 0, 0, 0, 1, 0])
    s = sanity(p)
    assert s["separated"]
    assert s["fta pairs %"] == 12.5
    assert s["compare failed"] == 1
    assert s["suspicious impostors"] == 1          # impostor 0.12 <= genuine median 0.15
    assert list(s["_suspicious_idx"]) == [5]


def test_sanity_similarity(tmp_path):
    p = fake_scores(tmp_path / "s.npz", score=[0.9, 0.8, 0.1, 0.2], status=[OK] * 4,
                    genuine=[1, 1, 0, 0], score_type="similarity")
    s = sanity(p)
    assert s["separated"] and s["suspicious impostors"] == 0


@pytest.mark.parametrize("algorithm", ["open_iris", "hdbif", "arciris"])
def test_mmu1_scores_are_consistent(algorithm):
    path = RESULTS / "scores" / algorithm / "mmu1_all.npz"
    if not path.exists():
        pytest.skip("run: python scripts/run_experiments.py --dataset mmu1")
    z = np.load(path, allow_pickle=False)
    pairs = np.load(RESULTS / "pairs" / "mmu1_all.npz", allow_pickle=False)
    assert np.array_equal(z["i"], pairs["i"]) and np.array_equal(z["genuine"], pairs["genuine"])
    assert np.all(np.isnan(z["score"]) == (z["status"] != OK))   # NaN exactly where not compared
    assert sanity(path)["separated"]
