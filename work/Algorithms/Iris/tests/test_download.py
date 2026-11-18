"""Tests for scripts/download_datasets.py (Phase 1). No network needed."""

import importlib.util
import zipfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("download_datasets", ROOT / "scripts/download_datasets.py")
dd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dd)


def make_zip(path: Path, members: dict) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        for name, data in members.items():
            z.writestr(name, data)
    return path


def test_extract_normal_archive(tmp_path):
    archive = make_zip(tmp_path / "ok.zip", {"db/1/left/a.bmp": b"x", "db/1/right/b.bmp": b"y"})
    n = dd.safe_extract(archive, tmp_path / "out")
    assert n == 2
    assert (tmp_path / "out/db/1/left/a.bmp").read_bytes() == b"x"


def test_extract_refuses_paths_outside_target(tmp_path):
    archive = make_zip(tmp_path / "evil.zip", {"../escape.txt": b"x"})
    with pytest.raises(RuntimeError, match="Unsafe path"):
        dd.safe_extract(archive, tmp_path / "out")
    assert not (tmp_path / "escape.txt").exists()


def test_checksums_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(dd, "CHECKSUMS", tmp_path / "sums")
    dd.write_checksums({"b.zip": "22", "a.zip": "11"})
    assert dd.read_checksums() == {"a.zip": "11", "b.zip": "22"}


def test_every_dataset_has_download_and_folder():
    config = yaml.safe_load(open(ROOT / "configs/datasets.yaml"))
    for key, spec in config["datasets"].items():
        assert spec["download"].startswith("https://"), key
        assert spec["folder"].startswith(key + "/"), key  # extracted into data/<key>/
