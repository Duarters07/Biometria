"""Tests for the comparison protocol (Phase 3). Run from work/Algorithms/Iris/: pytest -q"""

import numpy as np
import pandas as pd
import pytest

from iris_vault.paths import RESULTS
from iris_vault.protocol.pairs import Pairs, build_pairs, expected_counts, split_persons


def toy_manifest(persons=5, per_eye=4):
    rows = []
    for p in range(persons):
        for eye in ("left", "right"):
            for k in range(per_eye):
                rows.append({"image_id": f"d/{p}/{eye}/{k}", "subject": str(p), "eye": eye,
                             "class_id": f"d/{p}/{eye}"})
    return pd.DataFrame(rows)


def test_counts_match_module5_formulas():
    # Module 5: genuine = N * M(M-1)/2 per side; impostors all pairs of other users, same side here
    m = toy_manifest(persons=5, per_eye=4)
    p = build_pairs(m, "d", "all", "all", seed=1)
    assert p.n_genuine == 2 * 5 * (4 * 3 // 2)                 # 60
    assert p.n_impostor == 2 * (20 * 19 // 2 - 5 * (4 * 3 // 2))  # 2 * (190 - 30) = 320
    assert expected_counts(m) == {"genuine": p.n_genuine, "impostor_all": p.n_impostor}


def test_impostors_are_other_persons_same_side():
    m = toy_manifest().sort_values("image_id").reset_index(drop=True)
    p = build_pairs(m, "d", "all", "all", seed=1)
    meta = m.set_index("image_id").loc[p.image_ids]
    imp = ~p.genuine
    assert np.all(meta["subject"].to_numpy()[p.i[imp]] != meta["subject"].to_numpy()[p.j[imp]])
    assert np.all(meta["eye"].to_numpy()[p.i[imp]] == meta["eye"].to_numpy()[p.j[imp]])


def test_sampled_impostors_unique_and_deterministic():
    m = toy_manifest(persons=30, per_eye=5)
    a = build_pairs(m, "d", "dev", 500, seed=7)
    b = build_pairs(m, "d", "dev", 500, seed=7)
    c = build_pairs(m, "d", "dev", 500, seed=8)
    assert a.n_impostor == 500
    assert len(np.unique(np.stack([a.i, a.j], 1), axis=0)) == len(a.i)
    assert a.content_hash() == b.content_hash()
    assert a.content_hash() != c.content_hash()


def test_split_is_by_person_and_deterministic():
    persons = [str(k) for k in range(101)]
    s1 = split_persons(persons, {"dev": 0.5, "test": 0.5}, seed=3)
    s2 = split_persons(persons, {"dev": 0.5, "test": 0.5}, seed=3)
    assert s1 == s2
    assert set(s1.values()) == {"dev", "test"}
    assert abs(sum(v == "dev" for v in s1.values()) - 50) <= 1
    assert split_persons(persons, None, seed=3) == {p: "all" for p in persons}


def test_save_load_roundtrip(tmp_path):
    p = build_pairs(toy_manifest(), "d", "all", "all", seed=1)
    p.save(tmp_path / "x.npz")
    q = Pairs.load(tmp_path / "x.npz")
    assert q.content_hash() == p.content_hash()


def test_recorded_hashes_match_generated_files():
    from iris_vault.paths import ROOT

    hashes = ROOT / "protocols/pairs.sha256"
    if not hashes.exists() or not (RESULTS / "pairs").is_dir():
        pytest.skip("pairs not generated (python scripts/make_pairs.py)")
    for line in hashes.read_text().splitlines():
        digest, name = line.split()
        path = RESULTS / "pairs" / name
        if path.exists():
            assert Pairs.load(path).content_hash() == digest, name
