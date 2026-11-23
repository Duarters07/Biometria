"""Phase 3: split persons into dev/test and build the genuine and impostor pair lists.

Rules are in configs/protocol.yaml. Pairs are stored as indices into the list of image ids of
the split, together with that list, so a pair file is self-contained:

    results/pairs/<dataset>_<split>.npz
        image_ids  (n,)  str     image ids of the split (manifest image_id), sorted
        i, j       (p,)  int32   indices into image_ids, always i < j
        genuine    (p,)  bool

Each pair file has a content hash (independent of how numpy writes the archive), recorded in
protocols/pairs.sha256, so everybody can check they compare exactly the same pairs.
"""

import hashlib
from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np
import pandas as pd
import yaml

from ..paths import CONFIGS


def load_protocol() -> dict:
    return yaml.safe_load(open(CONFIGS / "protocol.yaml"))


@dataclass
class Pairs:
    dataset: str
    split: str
    image_ids: np.ndarray
    i: np.ndarray
    j: np.ndarray
    genuine: np.ndarray

    @property
    def n_genuine(self) -> int:
        return int(self.genuine.sum())

    @property
    def n_impostor(self) -> int:
        return int((~self.genuine).sum())

    def content_hash(self) -> str:
        h = hashlib.sha256()
        h.update("\n".join(self.image_ids).encode())
        for a in (self.i, self.j, self.genuine):
            h.update(np.ascontiguousarray(a).tobytes())
        return h.hexdigest()

    def save(self, path) -> None:
        np.savez_compressed(path, image_ids=self.image_ids, i=self.i, j=self.j, genuine=self.genuine)

    @classmethod
    def load(cls, path, dataset: str = "", split: str = "") -> "Pairs":
        z = np.load(path, allow_pickle=False)
        return cls(dataset, split, z["image_ids"], z["i"], z["j"], z["genuine"])


def split_persons(persons, fractions: Optional[Dict[str, float]], seed: int) -> Dict[str, str]:
    """Person -> split name. Deterministic for a given seed and set of persons."""
    persons = sorted(set(persons))
    if not fractions:
        return {p: "all" for p in persons}
    order = np.random.default_rng(seed).permutation(len(persons))
    names = list(fractions)
    bounds = np.cumsum([fractions[n] for n in names])
    bounds = np.round(bounds / bounds[-1] * len(persons)).astype(int)
    out, start = {}, 0
    for name, end in zip(names, bounds):
        for k in order[start:end]:
            out[persons[k]] = name
        start = end
    return out


def build_pairs(manifest: pd.DataFrame, dataset: str, split: str, impostors, seed: int,
                impostor_sides: str = "same", genuine_sessions: str = "any") -> Pairs:
    """Genuine pairs: all. Impostor pairs: different person, same hand side (impostor_sides="same")
    or any side ("any"); all or a sample."""
    m = manifest.sort_values("image_id").reset_index(drop=True)
    ids = m["image_id"].to_numpy(dtype=str)
    cls = m["class_id"].to_numpy()
    person = m["subject"].to_numpy()

    session = m["session"].to_numpy() if "session" in m else np.full(len(m), "")
    gi, gj = [], []
    for idx in m.groupby("class_id").indices.values():
        if len(idx) > 1:
            a, b = np.triu_indices(len(idx), k=1)
            keep = session[idx[a]] != session[idx[b]] if genuine_sessions == "cross" else np.ones(len(a), bool)
            gi.append(idx[a][keep])
            gj.append(idx[b][keep])

    ii, ij = [], []
    rng = np.random.default_rng(seed)
    if impostor_sides == "any":
        sides = [m.index.to_numpy()]
    else:
        sides = [m.index[m["hand"] == side].to_numpy() for side in ("left", "right")]
    if impostors == "all":
        for idx in sides:
            a, b = np.triu_indices(len(idx), k=1)
            keep = person[idx[a]] != person[idx[b]]
            ii.append(idx[a][keep])
            ij.append(idx[b][keep])
    else:
        # Uniform sample without replacement, shared between sides in proportion to their size
        total = sum(len(s) * (len(s) - 1) // 2 for s in sides)
        for idx in sides:
            want = int(round(int(impostors) * (len(idx) * (len(idx) - 1) // 2) / total))
            chosen = np.empty((0, 2), dtype=np.int64)
            while len(chosen) < want:
                a = rng.integers(0, len(idx), size=2 * want)
                b = rng.integers(0, len(idx), size=2 * want)
                lo, hi = np.minimum(a, b), np.maximum(a, b)
                ok = (lo != hi) & (person[idx[lo]] != person[idx[hi]])
                cand = np.unique(np.concatenate([chosen, np.stack([lo[ok], hi[ok]], axis=1)]), axis=0)
                chosen = cand
            chosen = chosen[rng.permutation(len(chosen))[:want]]
            chosen = chosen[np.lexsort((chosen[:, 1], chosen[:, 0]))]
            ii.append(idx[chosen[:, 0]])
            ij.append(idx[chosen[:, 1]])

    cat = lambda parts: np.concatenate(parts).astype(np.int32) if parts else np.empty(0, np.int32)  # noqa: E731
    gi, gj, ii, ij = cat(gi), cat(gj), cat(ii), cat(ij)
    i = np.concatenate([gi, ii])
    j = np.concatenate([gj, ij])
    genuine = np.concatenate([np.ones(len(gi), bool), np.zeros(len(ii), bool)])
    assert np.all(i < j)
    assert np.all((cls[i] == cls[j]) == genuine)  # same-class pairs of one session are simply not compared
    return Pairs(dataset, split, ids, i, j, genuine)


def expected_counts(manifest: pd.DataFrame, impostor_sides: str = "same", genuine_sessions: str = "any") -> Dict[str, int]:
    """Closed-form counts (Module 5): genuine = sum C(n_class, 2); exhaustive impostors per group
    (each side, or all images when impostor_sides="any") = C(n, 2) - pairs of the same person."""
    c2 = lambda n: n * (n - 1) // 2  # noqa: E731
    if genuine_sessions == "cross":  # pairs of the same class taken in different sessions
        per = manifest.groupby(["class_id", "session"]).size()
        genuine = int(sum(c2(g.sum()) - int(g.map(c2).sum()) for _, g in per.groupby(level=0)))
    else:
        genuine = int(manifest.groupby("class_id").size().map(c2).sum())
    impostor = 0
    groups = [manifest] if impostor_sides == "any" else [g for _, g in manifest.groupby("hand")]
    for side in groups:
        impostor += c2(len(side)) - int(side.groupby("subject").size().map(c2).sum())
    return {"genuine": genuine, "impostor_all": impostor}
