"""Fetch the external algorithm code into third_party/ (git-ignored).

The vein feature extractors (Maximum Curvature, Wide Line Detector) and the Miura matcher come
from Idiap's bob.bio.vein, used exactly as published. Only the algorithm files are needed: they
are plain numpy/scipy, so we take them from the pinned wheel on PyPI instead of installing the
whole bob framework (their only bob import, a base class, is replaced by an empty stub at load
time in src/palm_vault/algorithms/bob_vein.py; the files themselves are not modified).

    third_party/bob_bio_vein/      MaximumCurvature.py, WideLineDetector.py, MiuraMatch.py, COPYING
    third_party/bob_bio_vein.sha256

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/fetch_algorithms.py
"""

import hashlib
import io
import sys
import zipfile

import requests

from palm_vault.paths import THIRD_PARTY

WHEEL = ("https://files.pythonhosted.org/packages/4c/e6/577fdb36992f42db62508177487c1e6c5dc2b62a3425045ed8cd8cc5158e/"
         "bob.bio.vein-5.0.1-py2.py3-none-any.whl")
WHEEL_SHA256 = "7e02508f44c1e2c32920a5fcd5c2d166f0df6b6374cc676452becaac840b66a0"
FILES = {
    "bob/bio/vein/extractor/MaximumCurvature.py": "MaximumCurvature.py",
    "bob/bio/vein/extractor/WideLineDetector.py": "WideLineDetector.py",
    "bob/bio/vein/algorithm/MiuraMatch.py": "MiuraMatch.py",
    "bob.bio.vein-5.0.1.dist-info/COPYING": "COPYING",
}


def main() -> None:
    out = THIRD_PARTY / "bob_bio_vein"
    out.mkdir(parents=True, exist_ok=True)
    print("bob.bio.vein 5.0.1 (GPLv3) from PyPI ...")
    data = requests.get(WHEEL, timeout=120).content
    digest = hashlib.sha256(data).hexdigest()
    if digest != WHEEL_SHA256:
        sys.exit(f"[FAIL] wheel hash {digest} differs from the pinned {WHEEL_SHA256}")
    lines = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for src, dst in FILES.items():
            content = z.read(src)
            (out / dst).write_bytes(content)
            lines.append(f"{hashlib.sha256(content).hexdigest()}  bob_bio_vein/{dst}\n")
            print(f"  [OK] {dst}")
    (THIRD_PARTY / "bob_bio_vein.sha256").write_text("".join(lines))
    print(f"{len(lines)} files recorded in {THIRD_PARTY / 'bob_bio_vein.sha256'}")


if __name__ == "__main__":
    main()
