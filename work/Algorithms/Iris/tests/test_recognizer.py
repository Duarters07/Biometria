"""Tests for IrisRecognizer and set_recognizer (Phase 7). Run from work/Algorithms/Iris/: pytest -q

Uses the synthetic sample images of the CVRL repository (three different identities) and a
slightly altered copy of each as a second capture of the same eye.
"""

import importlib.util

import numpy as np
import pandas as pd
import pytest
import yaml

from iris_vault import EnrollmentError, IrisRecognizer, NotCalibratedError
from iris_vault.algorithms.base import load_gray
from iris_vault.paths import ROOT

SAMPLES = ROOT / "third_party/OpenSourceIrisRecognition/methods/HDBIF/Python/data"
pytestmark = pytest.mark.skipif(not SAMPLES.is_dir(), reason="run: python scripts/fetch_algorithms.py")


def altered(img, seed=0):
    rng = np.random.default_rng(seed)
    return np.clip(np.roll(img, (2, 3), axis=(0, 1)) + rng.normal(0, 4, img.shape), 0, 255).astype(np.uint8)


@pytest.fixture(scope="module")
def rec():
    return IrisRecognizer(algorithm="open_iris", threshold=0.34)   # explicit threshold for the tests


@pytest.fixture(scope="module")
def enrolled(rec):
    paths = sorted(SAMPLES.glob("*.png"))
    return {p.stem: rec.enroll(p, eye="left") for p in paths}, paths


def test_verify_same_eye_and_other_identity(rec, enrolled):
    gallery, paths = enrolled
    probe = rec.enroll(altered(load_gray(paths[0])), eye="left")
    assert rec.verify(probe, gallery[paths[0].stem]) is True
    assert rec.verify(probe, gallery[paths[1].stem]) is False


def test_identify_returns_the_right_person(rec, enrolled):
    gallery, paths = enrolled
    name, score = rec.identify(altered(load_gray(paths[2])), gallery, eye="left")   # image accepted as probe
    assert name == paths[2].stem and score < 0.34
    assert rec.identify(altered(load_gray(paths[2])), {k: v for k, v in gallery.items() if k != paths[2].stem}) is None


def test_template_save_load_roundtrip(rec, enrolled, tmp_path):
    gallery, paths = enrolled
    t = gallery[paths[0].stem]
    rec.save_template(t, tmp_path / "t.npz")
    assert rec.compare(rec.load_template(tmp_path / "t.npz"), t) == pytest.approx(rec.compare(t, t))


def test_enroll_failure_has_a_reason(rec):
    with pytest.raises(EnrollmentError) as e:
        rec.enroll(np.zeros((480, 640), np.uint8), eye="left")    # black image: nothing to segment
    assert e.value.reason


def test_uncalibrated_config_refuses_to_decide(tmp_path, enrolled):
    cfg = tmp_path / "r.yaml"
    cfg.write_text("algorithm: open_iris\nscore_type: distance\nthreshold: null\nstatus: provisional\n")
    r = IrisRecognizer(config=cfg)
    gallery, paths = enrolled
    t = gallery[paths[0].stem]
    assert np.isfinite(r.compare(t, t))                 # comparing works
    with pytest.raises(NotCalibratedError):
        r.verify(t, t)                                  # deciding needs a threshold


def test_accept_rule_for_similarity_scores(rec):
    r = object.__new__(IrisRecognizer)
    r.algorithm_name, r.status, r.threshold, r.score_type = "x", "test", 0.8, "similarity"
    assert r.accepts(0.9) and not r.accepts(0.7) and not r.accepts(float("nan"))


def test_set_recognizer_writes_calibrated_config():
    spec = importlib.util.spec_from_file_location("set_recognizer", ROOT / "scripts/set_recognizer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    op = pd.DataFrame([
        {"algorithm": "hdbif", "dataset": "casia_thousand", "split": "test", "threshold_from": "dev", "threshold": 0.31,
         "score_type": "distance", "fmr_%": 0.003, "fnmr_%": 2.5, "meets_1.80%": False, "fmr_confidence": "ok"},
        {"algorithm": "open_iris", "dataset": "casia_thousand", "split": "test", "threshold_from": "dev", "threshold": 0.33,
         "score_type": "distance", "fmr_%": 0.002, "fnmr_%": 1.5, "meets_1.80%": True, "fmr_confidence": "ok"},
    ])
    comparison = pd.DataFrame([
        {"algorithm": a, "dataset": "casia_thousand", "split": "test", "protocol": "counted",
         "fta_images_%": 1.0, "extract_s_per_img": 2.0} for a in ("hdbif", "open_iris")])
    cfg = yaml.safe_load(mod.build_config(op, comparison))
    assert cfg["algorithm"] == "open_iris" and cfg["threshold"] == 0.33 and cfg["status"] == "calibrated"
    assert yaml.safe_load(mod.build_config(op, comparison, "hdbif"))["algorithm"] == "hdbif"
