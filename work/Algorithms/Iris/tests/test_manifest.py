"""Tests for the dataset readers and manifest (Phase 2). Run from work/Algorithms/Iris/: pytest -q"""

from pathlib import Path

import pandas as pd
import pytest

from iris_vault.datasets.manifest import build_manifest, deduplicate, load_config
from iris_vault.datasets.readers import parse_gmbamu_eye, read_casia, read_mmu1
from iris_vault.paths import ROOT


@pytest.mark.parametrize("stem, expected", [
    ("R3", ("right", "3")),
    ("l12", ("left", "12")),
    ("R3'", ("right", "3")),
    ("R 1", ("right", "1")),
    ("R3.", ("right", "3")),
    ("108.R4", ("right", "4")),   # subject number prefix
    ("L1O", ("left", "10")),      # letter O typed for zero
    ("R", ("right", "")),
    ("12", None),                 # digits only: no eye label
    ("HARSH", None),
])
def test_parse_gmbamu_eye(stem, expected):
    assert parse_gmbamu_eye(stem) == expected


def test_read_casia_and_mmu1_layouts(tmp_path):
    for rel in ["001/L/S1001L01.jpg", "001/R/S1001R01.jpg", "001/L/Thumbs.db", "bad/X/a.jpg"]:
        (tmp_path / "casia" / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "casia" / rel).write_bytes(b"x")
    items = dict(read_casia(tmp_path / "casia"))
    assert items["001/L/S1001L01.jpg"] == {"subject": "001", "eye": "left", "index": "01"}
    assert items["001/R/S1001R01.jpg"]["eye"] == "right"
    assert items["001/L/Thumbs.db"].startswith("not an image")
    assert items["bad/X/a.jpg"] == "unexpected path layout"

    (tmp_path / "mmu/7/left").mkdir(parents=True)
    (tmp_path / "mmu/7/left/abcl3.bmp").write_bytes(b"x")
    assert dict(read_mmu1(tmp_path / "mmu"))["7/left/abcl3.bmp"] == {"subject": "7", "eye": "left", "index": "3"}


def row(image_id, subject, eye, md5):
    return {"image_id": image_id, "path": image_id, "subject": subject, "source_subject": subject,
            "eye": eye, "class_id": f"d/{subject}/{eye}", "md5": md5}


def test_deduplicate():
    images = pd.DataFrame([
        row("a1", "A", "left", "h1"),
        row("a2", "A", "left", "h1"),    # copy within the same eye -> dropped
        row("a3", "A", "left", "h2"),
        row("b1", "B", "left", "h2"),    # B shares a file with A -> B merged into A, copy dropped
        row("b2", "B", "left", "h3"),    # B's other image stays, now under person A
        row("c1", "C", "left", "h4"),
        row("c2", "C", "right", "h4"),   # same file labelled left and right -> both dropped
        row("d1", "D", "right", "h5"),
    ])
    out, dropped, merges = deduplicate(images, "d")
    assert set(out["image_id"]) == {"a1", "a3", "b2", "d1"}
    assert out.set_index("image_id").loc["b2", "subject"] == "A"
    assert out.set_index("image_id").loc["b2", "source_subject"] == "B"
    assert merges == 1
    assert out["md5"].is_unique
    reasons = dict(zip(dropped["path"], dropped["reason"]))
    assert reasons["a2"] == "identical copy of a1"
    assert reasons["c1"] == reasons["c2"] == "duplicate file with conflicting eye labels"


DATASETS = list(load_config()["datasets"])


@pytest.mark.parametrize("key", DATASETS)
def test_real_dataset_passes_checks(key):
    spec = load_config()["datasets"][key]
    if not (ROOT / "data" / spec["folder"]).is_dir():
        pytest.skip(f"{key} not downloaded (python scripts/download_datasets.py)")
    r = build_manifest(key)
    failed = [k for k, v in r.checks.items() if not v]
    assert not failed, failed
