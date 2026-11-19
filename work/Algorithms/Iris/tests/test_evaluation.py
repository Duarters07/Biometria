"""Tests for the evaluation metrics (Phases 5-6). Run from work/Algorithms/Iris/: pytest -q"""

import numpy as np
import pytest
from scipy.stats import norm

from iris_vault.evaluation.metrics import ScoreSet, person_bootstrap

OK, FTA = 0, 1


def gaussian_set(d=3.0, n_g=20000, n_i=200000, seed=0, protocol="ignored", score_type="distance"):
    rng = np.random.default_rng(seed)
    g = rng.normal(0, 1, n_g)
    i = rng.normal(d, 1, n_i)
    score = np.concatenate([g, i])
    if score_type == "similarity":
        score = -score
    genuine = np.concatenate([np.ones(n_g, bool), np.zeros(n_i, bool)])
    return ScoreSet.from_scores(score, np.zeros(len(score), np.uint8), genuine, score_type, protocol)


def test_eer_matches_theory():
    s = gaussian_set(d=3.0)
    assert s.eer() == pytest.approx(norm.cdf(-1.5), abs=0.004)   # 0.0668


def test_fnmr_at_fmr_matches_theory():
    s = gaussian_set(d=3.0)
    t = norm.ppf(1e-3, loc=3.0)                       # threshold giving FMR 1e-3
    assert s.fnmr_at_fmr(1e-3) == pytest.approx(1 - norm.cdf(t), abs=0.01)
    assert s.fmr(s.threshold_at_fmr(1e-3)) <= 1e-3   # never above the target


def test_similarity_scores_give_same_result():
    a, b = gaussian_set(score_type="distance"), gaussian_set(score_type="similarity")
    assert a.eer() == pytest.approx(b.eer())
    assert a.fnmr_at_fmr(1e-3) == pytest.approx(b.fnmr_at_fmr(1e-3))


def test_exact_small_case():
    # genuine 0.1 0.2 0.3 0.9 ; impostor 0.4 0.5 0.6 0.7 0.8 (distances)
    score = np.array([0.1, 0.2, 0.3, 0.9, 0.4, 0.5, 0.6, 0.7, 0.8])
    genuine = np.array([1, 1, 1, 1, 0, 0, 0, 0, 0], bool)
    s = ScoreSet.from_scores(score, np.zeros(9, np.uint8), genuine, "distance", "ignored")
    assert s.fmr(0.45) == pytest.approx(1 / 5)       # 0.4 accepted
    assert s.fnmr(0.45) == pytest.approx(1 / 4)      # 0.9 rejected
    assert s.fnmr_at_fmr(0.0) == pytest.approx(1 / 4)  # threshold 0.4: only 0.9 rejected
    assert s.fnmr_at_fmr(0.2) == pytest.approx(1 / 4)


def test_failures_ignored_vs_counted():
    score = np.array([0.1, 0.2, np.nan, 0.8, 0.9, np.nan])
    status = np.array([OK, OK, FTA, OK, OK, FTA], np.uint8)
    genuine = np.array([1, 1, 1, 0, 0, 0], bool)
    ign = ScoreSet.from_scores(score, status, genuine, "distance", "ignored")
    cnt = ScoreSet.from_scores(score, status, genuine, "distance", "counted")
    assert (ign.n_genuine, ign.n_impostor) == (2, 2)
    assert (cnt.n_genuine, cnt.n_impostor) == (3, 3)
    assert ign.fnmr(0.5) == 0.0
    assert cnt.fnmr(0.5) == pytest.approx(1 / 3)     # the failed genuine pair is a non-match
    assert cnt.fmr(10.0) == pytest.approx(2 / 3)     # the failed impostor pair is never a match


def test_unit_weights_change_nothing():
    s = gaussian_set(n_g=2000, n_i=20000)
    w = s.weighted(np.ones(22000))
    assert w.eer() == pytest.approx(s.eer(), abs=1e-6)
    assert w.fnmr_at_fmr(1e-3) == pytest.approx(s.fnmr_at_fmr(1e-3), abs=1e-6)


def test_bootstrap_interval_contains_estimate():
    rng = np.random.default_rng(1)
    persons = 60
    rows = []
    for p in range(persons):
        for _ in range(10):
            rows.append((p, p, True, rng.normal(0, 1)))
        for q in range(p + 1, persons):
            rows.append((p, q, False, rng.normal(3, 1)))
    pi, pj, gen, score = (np.array(c) for c in zip(*rows))
    s = ScoreSet.from_scores(score, np.zeros(len(score), np.uint8), gen.astype(bool), "distance", "ignored")
    ci = person_bootstrap({"ignored": s}, pi, pj, persons, lambda x: {"eer": x.eer()}, reps=100)
    lo, hi = ci["ignored"]["eer"]
    assert lo <= s.eer() <= hi and hi - lo < 0.05


def test_decidability():
    assert gaussian_set(d=3.0).decidability() == pytest.approx(3.0, abs=0.05)


# ---------------------------------------------------------------- report layer (uses MMU1 results if present)

from iris_vault.evaluation import report  # noqa: E402
from iris_vault.paths import RESULTS  # noqa: E402


def test_confidence_labels():
    assert report.confidence(49_500, 3e-5) == "not measurable"   # MMU1: ~1.5 expected errors
    assert report.confidence(2_500_000, 3e-5) == "ok"            # CASIA-Thousand split: 75
    assert report.confidence(500_000, 3e-5) == "low"


def test_operating_point_uses_dev_threshold():
    rng = np.random.default_rng(0)

    def run(split, shift):
        g, i = rng.normal(0, 1, 5000), rng.normal(4 + shift, 1, 200000)
        score = np.concatenate([g, i])
        gen = np.concatenate([np.ones(5000, bool), np.zeros(200000, bool)])
        sets = {p: ScoreSet.from_scores(score, np.zeros(len(score), np.uint8), gen, "distance", p) for p in report.PROTOCOLS}
        return report.Run("a", "casia_thousand", split, "distance", sets, None, None, 0, 0.0, 0.0)

    dev, test = run("dev", 0.0), run("test", 0.0)
    op = report.operating_points([dev, test])
    assert list(op["split"]) == ["test"] and op.iloc[0]["threshold_from"] == "dev"
    assert op.iloc[0]["threshold"] == pytest.approx(dev.sets["counted"].threshold_at_fmr(3e-5))
    assert op.iloc[0]["fmr_%"] < 0.03            # close to 3e-5 = 0.003 %


def test_selection_and_validation_say_not_available_without_thousand():
    empty = report.pd.DataFrame(columns=["algorithm", "dataset", "split", "protocol"])
    assert "Not available" in report.validation_report(empty)
    assert "Not available" in report.selection_report(report.pd.DataFrame(), empty)


def test_evaluate_on_mmu1(tmp_path, monkeypatch):
    if not (RESULTS / "scores" / "open_iris" / "mmu1_all.npz").exists():
        pytest.skip("run: python scripts/run_experiments.py --dataset mmu1")
    monkeypatch.setattr(report, "OUT", tmp_path)
    out = report.evaluate(reps=10, datasets=["mmu1"])
    table = report.pd.read_csv(tmp_path / "comparison.csv")
    assert set(table["protocol"]) == {"counted", "ignored"}
    assert (table["eer_%"] < 5).all()
    assert (tmp_path / "figures" / "det_mmu1_all.png").stat().st_size > 10_000
    assert out["selection"].exists() and out["validation"].exists()
