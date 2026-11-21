"""Phase 1: download and extract the palm vein dataset listed in configs/datasets.yaml.

Each archive is downloaded to data/_downloads/, checked, and extracted into data/<dataset key>/.
The SHA-256 of every archive is recorded in configs/datasets.sha256 (committed), so other group
members can check they have the same files. A dataset already extracted is skipped.

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/download_datasets.py                    # all datasets
    python scripts/download_datasets.py --only mmu_palm        # one dataset
    python scripts/download_datasets.py --force            # download and extract again
    python scripts/download_datasets.py --keep-archives    # do not delete the .zip files
"""

import argparse
import hashlib
import shutil
import sys
import zipfile
from pathlib import Path

import requests
import yaml
from tqdm import tqdm

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/datasets.yaml"
CHECKSUMS = ROOT / "configs/datasets.sha256"
DONE_MARK = ".download_complete"
# Kaggle answers 404 to the default python-requests User-Agent; any explicit client name works.
HEADERS = {"User-Agent": "palm-vault-downloader/0.1"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_checksums() -> dict:
    if not CHECKSUMS.exists():
        return {}
    pairs = (line.split() for line in CHECKSUMS.read_text().splitlines() if line.strip())
    return {name: digest for digest, name in pairs}


def write_checksums(sums: dict) -> None:
    CHECKSUMS.write_text("".join(f"{digest}  {name}\n" for name, digest in sorted(sums.items())))


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    with requests.get(url, headers=HEADERS, stream=True, timeout=60, allow_redirects=True) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0)) or None
        with open(tmp, "wb") as fh, tqdm(total=total, unit="B", unit_scale=True, desc=dest.stem) as bar:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
                bar.update(len(chunk))
    tmp.rename(dest)


def safe_extract(archive: Path, target: Path) -> int:
    """Extract a zip, refusing members that would land outside target (zip slip)."""
    target = target.resolve()
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            out = (target / member.filename).resolve()
            if target != out and target not in out.parents:
                raise RuntimeError(f"Unsafe path in {archive.name}: {member.filename}")
        z.extractall(target)
        return sum(1 for m in z.infolist() if not m.is_dir())


def process(key: str, spec: dict, data_root: Path, sums: dict, force: bool, keep: bool) -> None:
    target = data_root / key
    if (target / DONE_MARK).exists() and not force:
        print(f"[{key}] already extracted in {target.relative_to(ROOT)}")
        return

    archive = data_root / "_downloads" / f"{key}.zip"
    if force or not archive.exists():
        print(f"[{key}] downloading {spec['download']}")
        download(spec["download"], archive)

    if not zipfile.is_zipfile(archive):
        archive.unlink()
        raise RuntimeError(f"[{key}] the download is not a zip file (the source may require a login)")

    digest = sha256(archive)
    known = sums.get(f"{key}.zip")
    if known and known != digest:
        # Kaggle rebuilds its archives, so a different hash is a warning; Phase 2 checks the contents.
        print(f"[{key}] WARNING: SHA-256 differs from configs/datasets.sha256 (recorded {known[:12]}..., got {digest[:12]}...)")
    sums[f"{key}.zip"] = digest

    if target.exists():
        shutil.rmtree(target)
    n = safe_extract(archive, target)
    folder = data_root / spec["folder"]
    if not folder.is_dir():
        raise RuntimeError(f"[{key}] expected folder not found after extraction: {folder}")
    (target / DONE_MARK).write_text(digest + "\n")
    print(f"[{key}] {n} files extracted, images in {folder.relative_to(ROOT)}")

    if not keep:
        archive.unlink()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="dataset key from configs/datasets.yaml")
    ap.add_argument("--force", action="store_true", help="download and extract again")
    ap.add_argument("--keep-archives", action="store_true", help="keep the .zip files in data/_downloads/")
    args = ap.parse_args()

    config = yaml.safe_load(open(CONFIG))
    data_root = ROOT / config["root"]
    datasets = config["datasets"]
    if args.only and args.only not in datasets:
        sys.exit(f"Unknown dataset '{args.only}'. Available: {', '.join(datasets)}")

    sums = read_checksums()
    failed = []
    for key, spec in datasets.items():
        if args.only and key != args.only:
            continue
        try:
            process(key, spec, data_root, sums, args.force, args.keep_archives)
        except Exception as e:  # keep going with the other datasets, report at the end
            failed.append(key)
            print(f"[{key}] FAILED: {e}")
        write_checksums(sums)

    downloads = data_root / "_downloads"
    if downloads.exists() and not any(downloads.iterdir()):
        downloads.rmdir()
    if failed:
        sys.exit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
