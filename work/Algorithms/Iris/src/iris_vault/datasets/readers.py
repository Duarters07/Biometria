"""One reader per dataset layout. Each yields every file under the dataset folder, either as an
image record (subject + eye known) or as a dropped file with the reason it was dropped.

Class definition used everywhere: one class = one eye of one subject (left and right irises of
the same person are different classes, as in the iris literature).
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


def read_casia(folder: Path) -> Iterator[Item]:
    """CASIA-IrisV4 subsets: <subject>/<L|R>/S<n><subject><L|R><index>.jpg"""
    for p in _files(folder):
        rel = p.relative_to(folder)
        reason = _not_image(p)
        if reason:
            yield str(rel), reason
            continue
        if len(rel.parts) != 3 or rel.parts[1] not in ("L", "R"):
            yield str(rel), "unexpected path layout"
            continue
        subject, eye_dir, _ = rel.parts
        yield str(rel), {"subject": subject, "eye": "left" if eye_dir == "L" else "right", "index": p.stem[-2:]}


def read_mmu1(folder: Path) -> Iterator[Item]:
    """MMU1: <subject>/<left|right>/<name><index>.bmp"""
    for p in _files(folder):
        rel = p.relative_to(folder)
        reason = _not_image(p)
        if reason:
            yield str(rel), reason
            continue
        if len(rel.parts) != 3 or rel.parts[1] not in ("left", "right"):
            yield str(rel), "unexpected path layout"
            continue
        subject, eye, _ = rel.parts
        yield str(rel), {"subject": subject, "eye": eye, "index": re.sub(r"\D", "", p.stem)}


GMBAMU_GENDER = {"female_iris": "female", "male_iris": "male"}


def parse_gmbamu_eye(stem: str) -> Optional[Tuple[str, str]]:
    """Eye and index from the irregular GMBAMU file names, or None if the name has no eye label.

    Handles: R3, r3, R3', R 1, R3., 108.R4 (subject prefix), L1O (letter O typed for zero), R.
    Names made only of digits (e.g. "12") carry no eye label and return None.
    """
    s = re.sub(r"^\d+\.", "", stem.strip())          # 108.R4 -> R4
    s = re.sub(r"[\s'.]", "", s)                      # R 1, R3', R3. -> R1, R3, R3
    m = re.fullmatch(r"([LRlr])([0-9Oo]*)", s)
    if not m:
        return None
    eye = "left" if m.group(1).upper() == "L" else "right"
    index = m.group(2).upper().replace("O", "0")      # L1O -> L10
    return eye, index


def read_gmbamu(folder: Path) -> Iterator[Item]:
    """GMBAMU-IRIS: Age <a-b>/<Gender folder>/<subject folder>/[Iris/]<eye label>.jpg"""
    for p in _files(folder):
        rel = p.relative_to(folder)
        reason = _not_image(p)
        if reason:
            yield str(rel), reason
            continue
        if len(rel.parts) not in (4, 5) or not rel.parts[0].startswith("Age "):
            yield str(rel), "unexpected path layout"
            continue
        age_dir, gender_dir, subject_dir = rel.parts[:3]
        parsed = parse_gmbamu_eye(p.stem)
        if parsed is None:
            yield str(rel), "no eye label in file name"
            continue
        eye, index = parsed
        yield str(rel), {
            # folder names repeat across age groups, so the subject id is the full path
            "subject": f"{age_dir}/{gender_dir}/{subject_dir}",
            "eye": eye,
            "index": index,
            "age_group": age_dir.replace("Age ", ""),
            "gender": GMBAMU_GENDER.get(gender_dir.lower(), "unknown"),
        }


READERS = {"casia": read_casia, "mmu1": read_mmu1, "gmbamu": read_gmbamu}
