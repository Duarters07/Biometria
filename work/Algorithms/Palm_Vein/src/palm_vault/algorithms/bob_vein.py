"""Vein-pattern algorithms from Idiap's bob.bio.vein (Miura et al.; Huang et al.), as published.

    mc_miura   Maximum Curvature (Miura 2005) binary vein map + Miura cross-correlation match
    wld_miura  Wide Line Detector (Huang 2010) binary vein map + Miura cross-correlation match

The bob files are loaded from third_party/bob_bio_vein (scripts/fetch_algorithms.py). Their only
bob dependency is a base class (Extractor / BioAlgorithm) that stores constructor arguments;
an empty stand-in is registered as bob.bio.base before loading, so the algorithm code runs
unchanged without the bob framework.

Input: the dataset's palm ROI, resized to size x size (ROIs vary from ~100 to ~170 px). The
whole ROI is palm, so the mask is all ones. Score: Miura's normalised correlation, between 0 and
0.5, higher = more similar (similarity). ch/cw = maximum search displacement in pixels (bob's
finger defaults 80/90 are for 300+ px finger images; here scaled to the 128 px palm ROI).
"""

import importlib.util
import sys
import types

import cv2
import numpy as np

from ..paths import THIRD_PARTY
from .base import ExtractionFailure, PalmAlgorithm, Template

_BOB = THIRD_PARTY / "bob_bio_vein"


def _install_stub() -> None:
    if "bob.bio.base" in sys.modules:
        return

    class _Base:
        def __init__(self, *args, **kwargs):
            pass

    names = ["bob", "bob.bio", "bob.bio.base", "bob.bio.base.extractor", "bob.bio.base.pipelines",
             "bob.bio.base.algorithm"]
    for n in names:
        sys.modules.setdefault(n, types.ModuleType(n))
    sys.modules["bob.bio.base.extractor"].Extractor = _Base
    sys.modules["bob.bio.base.pipelines"].BioAlgorithm = _Base
    sys.modules["bob.bio.base.algorithm"].Distance = _Base


def _load(name: str):
    path = _BOB / f"{name}.py"
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run: python scripts/fetch_algorithms.py")
    _install_stub()
    spec = importlib.util.spec_from_file_location(f"_bob_vein_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name)


class _MiuraBase(PalmAlgorithm):
    score_type = "similarity"
    extractor_name = ""

    def __init__(self, size: int = 128, ch: int = 20, cw: int = 20, **extractor_params):
        self.size = int(size)
        self.extractor = _load(self.extractor_name)(**extractor_params)
        self.matcher = _load("MiuraMatch")(ch=int(ch), cw=int(cw))

    def extract(self, image: np.ndarray, hand, image_id: str = "") -> Template:
        img = cv2.resize(image, (self.size, self.size), interpolation=cv2.INTER_AREA)
        mask = np.ones(img.shape, dtype=bool)
        veins = self.extractor((self._prepare(img), mask))
        veins = np.asarray(veins) > 0
        if not veins.any():
            raise ExtractionFailure("empty_vein_map")
        return {"veins": veins.astype(np.uint8)}

    @staticmethod
    def _prepare(img: np.ndarray) -> np.ndarray:
        return img.astype(np.float64)

    def compare(self, t1: Template, t2: Template) -> float:
        return float(self.matcher.score(t1["veins"], t2["veins"]))


class MaximumCurvatureMiura(_MiuraBase):
    name = "mc_miura"
    extractor_name = "MaximumCurvature"


class WideLineMiura(_MiuraBase):
    name = "wld_miura"
    extractor_name = "WideLineDetector"

    @staticmethod
    def _prepare(img: np.ndarray) -> np.ndarray:
        # bob's finger pipeline feeds WLD a histogram-equalised image; do the same
        return cv2.equalizeHist(img).astype(np.float64)
