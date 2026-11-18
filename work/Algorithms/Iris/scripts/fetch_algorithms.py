"""Fetch the external CVRL algorithms (code + weights) into third_party/.

open-iris is installed with pip and needs nothing here. HDBIF and ArcIris live in the
CVRL repository: we clone only their Python folders at a fixed commit, then download from
their public Google Drive folders **only the weight files their published config uses**
(the HDBIF folder alone has hundreds of filter files, and Google Drive rate-limits them).

Note: HDBIF's cfg.yaml asks for resnet18-1543-...pth, which is only in the ArcIris Drive
folder, so files are looked up across both folders by name.

Usage (from work/Algorithms/Iris/):
    python scripts/fetch_algorithms.py            # fetch what is missing
    python scripts/fetch_algorithms.py --force    # fetch again
"""

import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path

import gdown
import yaml

ROOT = Path(__file__).resolve().parents[1]
THIRD_PARTY = ROOT / "third_party"

CVRL_REPO = "https://github.com/CVRL/OpenSourceIrisRecognition.git"
CVRL_COMMIT = "90a72ff7d71428c3e773bb28848051e4b17e38a7"  # 2026-11-16
CVRL_DIR = THIRD_PARTY / "OpenSourceIrisRecognition"

# Google Drive folders linked from each method's readme.md
DRIVE_FOLDERS = [
    "https://drive.google.com/drive/folders/1GU3jccid9ljghZrV5CvcLY4xuhWSaEsM",  # HDBIF: models/, filters_pt/
    "https://drive.google.com/drive/folders/1TrDiqw5-JyIIP9pEwB742yNwjg-IeN3j",  # ArcIris: models
]

# Python folder, config file, and how to turn the config into the list of files it needs
METHODS = {
    "hdbif": {
        "path": "methods/HDBIF/Python",
        "cfg": "cfg.yaml",
        "files": lambda c: [
            c["mask_model_path"],
            c["circle_model_path"],
            c["recog_bsif_dir"] + "ICAtextureFilters_{0}x{0}_{1}bit.pt".format(c["recog_filter_size"], c["recog_num_filters"]),
        ],
    },
    "arciris": {
        "path": "methods/ArcIris/Python",
        "cfg": "cfg_baseline.yaml",
        "files": lambda c: [c["circle_model_path"], c["nn_model_path"]],
    },
}


def run(cmd, cwd=None):
    print("$", " ".join(cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def fetch_code(force):
    if CVRL_DIR.exists() and not force:
        print(f"[code] {CVRL_DIR.relative_to(ROOT)} already present")
        return
    shutil.rmtree(CVRL_DIR, ignore_errors=True)
    CVRL_DIR.parent.mkdir(parents=True, exist_ok=True)
    run(["git", "clone", "--filter=blob:none", "--no-checkout", CVRL_REPO, str(CVRL_DIR)])
    run(["git", "sparse-checkout", "set", *[m["path"] for m in METHODS.values()]], cwd=CVRL_DIR)
    run(["git", "checkout", CVRL_COMMIT], cwd=CVRL_DIR)


def drive_index():
    """File name -> Google Drive id, across all folders (listing only, no download)."""
    index = {}
    for url in DRIVE_FOLDERS:
        for f in gdown.download_folder(url=url, skip_download=True, quiet=True):
            index.setdefault(Path(f.path).name, f.id)
    return index


def needed_files():
    """(method, absolute destination) for every weight file the published configs use."""
    out = []
    for name, spec in METHODS.items():
        method_dir = CVRL_DIR / spec["path"]
        cfg = yaml.safe_load(open(method_dir / spec["cfg"]))
        for rel in spec["files"](cfg):
            out.append((name, (method_dir / rel).resolve()))
    return out


def fetch_weights(force):
    todo = [(m, dst) for m, dst in needed_files() if force or not dst.exists()]
    if not todo:
        print("[weights] all present")
        return
    index = drive_index()
    for method, dst in todo:
        if dst.name not in index:
            raise SystemExit(f"[weights] {dst.name} ({method}) not found in the Drive folders")
        dst.parent.mkdir(parents=True, exist_ok=True)
        print(f"[weights] {method}: {dst.name}")
        gdown.download(id=index[dst.name], output=str(dst), quiet=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_manifest():
    """Record SHA-256 of every weight file, so a later download can be checked."""
    lines = sorted({f"{sha256(dst)}  {dst.relative_to(THIRD_PARTY)}" for _, dst in needed_files()})
    out = THIRD_PARTY / "weights.sha256"
    out.write_text("\n".join(lines) + "\n")
    print(f"[weights] {len(lines)} files recorded in {out.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="download again even if present")
    args = ap.parse_args()
    fetch_code(args.force)
    fetch_weights(args.force)
    write_manifest()


if __name__ == "__main__":
    main()
