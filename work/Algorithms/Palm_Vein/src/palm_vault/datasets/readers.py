"""One reader per dataset layout. Each yields every relevant file under the dataset folder, either
as an image record (subject + hand known) or as a dropped file with the reason it was dropped.

Class definition used everywhere: one class = one hand of one person (left and right palms of
the same person are different classes).
"""

import re
from pathlib import Path
from typing import Iterator, Optional, Tuple, Union

IMAGE_EXTS = {".jpg", ".jpeg", ".bmp", ".png", ".tif", ".tiff"}

# (relative path inside the dataset folder, record dict) or (relative path, "dropped: reason")
Item = Tuple[str, Union[dict, str]]


def _files(folder: Path) -> Iterator[Path]:
    return (p for p in sorted(folder.rglob("*")) if p.is_file())


def _not_image(p: Path) -> Optional[str]:
    return None if p.suffix.lower() in IMAGE_EXTS else f"not an image ({p.suffix or 'no extension'})"


# 001P_VL01.bmp or 005_P_VL01.bmp: subject, "P" = palm ROI, V = vein, L|R = hand, index
MMU_PALM = re.compile(r"^(\d+)_?P_V([LR])(\d+)$", re.IGNORECASE)
# other image kinds in the same folders (original hand image, finger crops): not palm vein
MMU_OTHER = re.compile(r"^\d+_?[IMORLT]_V[LR]\d+", re.IGNORECASE)


def read_mmu_palm(folder: Path) -> Iterator[Item]:
    """MMU DB_Vein: <subject>/<subject>[_]P_V<L|R><index>.bmp (palm ROIs). Files of the other
    kinds (O = original, I/M/R/L/T = fingers) are skipped silently: they are not palm vein data."""
    for p in _files(folder):
        rel = p.relative_to(folder)
        if MMU_OTHER.match(p.stem):
            continue
        reason = _not_image(p)
        if reason:
            yield str(rel), reason
            continue
        if len(rel.parts) != 2:
            yield str(rel), "inside a subfolder (archive/ copy, subject 0005)"
            continue
        m = MMU_PALM.match(p.stem)
        if not m:
            yield str(rel), "unknown file kind (name does not match the palm ROI pattern)"
            continue
        subject = rel.parts[0]
        if int(m.group(1)) != int(subject):
            yield str(rel), f"subject in name ({m.group(1)}) differs from folder ({subject})"
            continue
        yield str(rel), {"subject": subject, "hand": "left" if m.group(2).upper() == "L" else "right",
                         "index": m.group(3)}


# PolyU Multispectral Palmprint, NIR band, Kaggle copy: PolyU_I_by_ID/<palm>/I_<palm>_<nn>.jpg,
# nn 01-06 = session 1, 07-12 = session 2. One folder = one palm; which hand is not given.
POLYU = re.compile(r"^I_(\d+)_(\d+)$")


def read_polyu_nir(folder: Path) -> Iterator[Item]:
    for p in _files(folder):
        rel = p.relative_to(folder)
        reason = _not_image(p)
        if reason:
            yield str(rel), reason
            continue
        m = POLYU.match(p.stem)
        if not m or len(rel.parts) != 2 or int(m.group(1)) != int(rel.parts[0]):
            yield str(rel), "unknown file kind (name does not match the PolyU pattern)"
            continue
        n = int(m.group(2))
        yield str(rel), {"subject": rel.parts[0], "hand": "unknown", "index": m.group(2), "session": "1" if n <= 6 else "2"}


# CASIA Multi-Spectral Palmprint, 940 nm, Kaggle copy: CASIA_l_by_ID/<subject>/<subject>_l_940_<nn>.jpg,
# left hands only, nn 01-03 = session 1, 04-06 = session 2.
CASIA_MS = re.compile(r"^(\d+)_([lr])_940_(\d+)$", re.IGNORECASE)


def read_casia_ms940(folder: Path) -> Iterator[Item]:
    for p in _files(folder):
        rel = p.relative_to(folder)
        reason = _not_image(p)
        if reason:
            yield str(rel), reason
            continue
        m = CASIA_MS.match(p.stem)
        if not m or len(rel.parts) != 2 or int(m.group(1)) != int(rel.parts[0]):
            yield str(rel), "unknown file kind (name does not match the CASIA 940 nm pattern)"
            continue
        n = int(m.group(3))
        yield str(rel), {"subject": rel.parts[0], "hand": "left" if m.group(2).lower() == "l" else "right",
                         "index": m.group(3), "session": "1" if n <= 3 else "2"}


READERS = {"mmu_palm": read_mmu_palm, "polyu_nir": read_polyu_nir, "casia_ms940": read_casia_ms940}
