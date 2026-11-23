"""Build the manifest of a dataset: one row per usable image, plus the list of dropped files.

Manifest columns:
    image_id        unique id "<dataset>/<source_subject>/<hand>/<index>"
    dataset         dataset key from configs/datasets.yaml
    path            image path relative to data/ (git-ignored root)
    subject         person id after deduplication (see below)
    source_subject  subject folder as found in the dataset
    hand             left | right
    class_id        "<dataset>/<subject>/<hand>": one class = one hand of one person
    width, height
    md5             content hash, used to find byte-identical copies
    session             capture session, where the dataset provides it (for cross-session genuine pairs)
    age_group, gender   only where the dataset provides them, else empty

Deduplication (byte-identical files), applied to every dataset:
    - copies with conflicting hand labels (same file labelled left and right): all dropped;
    - subjects that share at least one identical file are the same person: merged;
    - subjects listed under same_person in configs/datasets.yaml (re-encoded copies): merged;
    - of each set of identical files, only the first (by path) is kept.
Without it, a copied image gives a genuine pair with distance 0, and a person copied into two
subject folders gives "impostor" pairs that are really genuine. (In the iris datasets this found
48 copies in CASIA-Thousand and 312 GMBAMU folders = 255 persons.)
"""

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

import pandas as pd
import yaml
from PIL import Image

from ..paths import CONFIGS, ROOT
from .readers import READERS

COLUMNS = ["image_id", "dataset", "path", "subject", "source_subject", "hand", "class_id",
           "width", "height", "md5", "session", "age_group", "gender"]


def load_config() -> dict:
    return yaml.safe_load(open(CONFIGS / "datasets.yaml"))


@dataclass
class ManifestResult:
    key: str
    images: pd.DataFrame
    dropped: pd.DataFrame
    expected: Dict[str, int]
    checks: Dict[str, bool] = field(default_factory=dict)
    raw: Dict[str, object] = field(default_factory=dict)   # counts before deduplication
    merges: int = 0                                        # subject folders merged into another person

    @property
    def ok(self) -> bool:
        return all(self.checks.values())


def build_manifest(key: str) -> ManifestResult:
    config = load_config()
    spec = config["datasets"][key]
    data_root = ROOT / config["root"]
    folder = data_root / spec["folder"]
    if not folder.is_dir():
        raise FileNotFoundError(f"{folder} not found. Run: python scripts/download_datasets.py --only {key}")

    rows, dropped = [], []
    for rel, item in READERS[spec["reader"]](folder):
        path = str((folder / rel).relative_to(data_root))
        if isinstance(item, str):
            dropped.append({"path": path, "reason": item})
            continue
        try:
            with Image.open(folder / rel) as im:  # reads the header only
                width, height = im.size
        except Exception as e:  # noqa: BLE001  (any decoding problem = unusable image)
            dropped.append({"path": path, "reason": f"unreadable image ({type(e).__name__})"})
            continue
        subject, hand = item["subject"], item["hand"]
        rows.append({
            "image_id": f"{key}/{subject}/{hand}/{item['index'] or Path(rel).stem}",
            "dataset": key,
            "path": path,
            "subject": subject,
            "source_subject": subject,
            "hand": hand,
            "class_id": f"{key}/{subject}/{hand}",
            "width": width,
            "height": height,
            "md5": hashlib.md5((folder / rel).read_bytes()).hexdigest(),
            "session": item.get("session", ""),
            "age_group": item.get("age_group", ""),
            "gender": item.get("gender", ""),
        })

    images = pd.DataFrame(rows, columns=COLUMNS)
    dropped = pd.DataFrame(dropped, columns=["path", "reason"])
    # Raw counts (as found on disk) are what the expected values in datasets.yaml describe
    raw = {"image files": len(images) + int(dropped["reason"].str.startswith(("no hand label", "unreadable")).sum()),
           "subjects": images["subject"].nunique(),
           "hands": images["class_id"].nunique(),
           "ids unique": images["image_id"].is_unique}
    images, dup_dropped, merges = deduplicate(images, key, spec.get("same_person", []))
    dropped = pd.concat([dropped, dup_dropped], ignore_index=True)
    result = ManifestResult(key, images, dropped, spec["expected"])
    result.raw, result.merges = raw, merges
    result.checks = validate(result)
    return result


def deduplicate(images: pd.DataFrame, key: str, same_person=()):
    """Remove byte-identical copies and merge subjects that share files (see module docstring)."""
    dropped = []

    # 1. identical files labelled with different hands: the label is unreliable, drop all copies
    conflict = images.groupby("md5")["hand"].transform("nunique") > 1
    for path in images.loc[conflict, "path"]:
        dropped.append({"path": path, "reason": "duplicate file with conflicting hand labels"})
    images = images[~conflict]

    # 2. merge subjects sharing a file (union-find); the person id is the first subject (sorted)
    parent = {s: s for s in images["subject"]}

    def find(s):
        while parent[s] != s:
            parent[s] = parent[parent[s]]
            s = parent[s]
        return s

    groups = list(images.groupby("md5")["subject"].unique())
    for listed in same_person:  # re-encoded copies that the hash cannot see
        missing = [s for s in listed if s not in parent]
        if missing:
            raise ValueError(f"same_person in configs/datasets.yaml: unknown subject(s) {missing}")
        groups.append(list(listed))
    for subjects in groups:
        for other in subjects[1:]:
            a, b = find(subjects[0]), find(other)
            if a != b:
                parent[max(a, b)] = min(a, b)
    images = images.copy()
    images["subject"] = images["subject"].map(find)
    images["class_id"] = key + "/" + images["subject"] + "/" + images["hand"]
    merges = int((images["source_subject"] != images["subject"]).groupby(images["source_subject"]).any().sum())

    # 3. keep one file per identical set
    images = images.sort_values("path")
    copy = images.duplicated("md5", keep="first")
    first = images.drop_duplicates("md5").set_index("md5")["image_id"]
    for _, row in images[copy].iterrows():
        dropped.append({"path": row["path"], "reason": f"identical copy of {first[row['md5']]}"})
    images = images[~copy].reset_index(drop=True)

    return images, pd.DataFrame(dropped, columns=["path", "reason"]), merges


def validate(r: ManifestResult) -> Dict[str, bool]:
    """Checks of Phase 2. Counts are compared before deduplication."""
    checks = {
        "image files = expected": r.raw["image files"] == r.expected["images"],
        "subjects = expected": r.raw["subjects"] == r.expected["subjects"],
        "every image has subject and hand": bool(r.images[["subject", "hand"]].notna().all().all()) and set(r.images["hand"]) <= {"left", "right", "unknown"},
        "image ids unique": r.raw["ids unique"] and r.images["image_id"].is_unique,
        "no identical files left": r.images["md5"].is_unique,
    }
    if "hands" in r.expected:
        checks["hands = expected"] = r.raw["hands"] == r.expected["hands"]
    return checks


def summary(r: ManifestResult) -> Dict[str, object]:
    per_class = r.images.groupby("class_id").size()
    sizes = r.images.groupby(["width", "height"]).size().sort_values(ascending=False)
    return {
        "dataset": r.key,
        "found (images/subjects)": f"{r.raw['image files']}/{r.raw['subjects']}",
        "subject folders merged": r.merges,
        "images": len(r.images),
        "subjects": r.images["subject"].nunique(),
        "hands (classes)": r.images["class_id"].nunique(),
        "images per hand (min/median/max)": f"{per_class.min()}/{int(per_class.median())}/{per_class.max()}",
        "hands with 1 image": int((per_class == 1).sum()),
        "genuine pairs": int((per_class * (per_class - 1) // 2).sum()),
        "image sizes": ", ".join(f"{w}x{h} ({n})" for (w, h), n in sizes.items()),
        "dropped": len(r.dropped),
        "checks": "ok" if r.ok else "FAILED: " + ", ".join(k for k, v in r.checks.items() if not v),
    }


def dropped_reasons(r: ManifestResult) -> List[str]:
    """Counts per kind of reason ("identical copy of X" grouped; details stay in the CSV)."""
    kinds = r.dropped["reason"].str.replace(r" of .*$", "", regex=True)
    return [f"{n} x {reason}" for reason, n in kinds.value_counts().items()]
