"""PalmRecognizer: the chosen palm vein algorithm, ready to use (Phase 7).

Whoever builds the suite or vault door only needs this class. The algorithm and the decision threshold come
from configs/recognizer.yaml (written by scripts/set_recognizer.py after the evaluation), so
changing the algorithm later is a change in that file, not in the code that uses it.

    from palm_vault import PalmRecognizer

    rec = PalmRecognizer(zone="suite")            # configs/recognizer.yaml; zone = "suite" or "vault"
    t1 = rec.enroll("palm_a.bmp", hand="left")    # template; raises EnrollmentError (with .reason)
    t2 = rec.enroll("palm_b.bmp", hand="left")
    rec.compare(t1, t2)                           # score in the algorithm's scale
    rec.verify(t2, t1)                            # True / False at the chosen threshold (1:1)
    rec.identify(t2, {"ceo": t1, "cfo": t3})      # best enrolled match or None (1:N)
    rec.save_template(t1, "ceo_left.npz"); rec.load_template("ceo_left.npz")

Images and templates are accepted interchangeably wherever a probe is expected. The two zones
use the same algorithm with different thresholds: the suite (palm vein alone, FMR 8.3e-6) is
stricter than the vault (third factor next to both irises, FMR 1e-4).
"""

from pathlib import Path
from typing import Dict, Optional, Tuple, Union

import numpy as np
import yaml

from .algorithms.base import ExtractionFailure, Template, load_gray
from .algorithms.registry import get_algorithm
from .paths import CONFIGS

ImageLike = Union[str, Path, np.ndarray]
Probe = Union[ImageLike, Template]


class EnrollmentError(ExtractionFailure):
    """The image could not be turned into a template (failure to acquire). See .reason."""


class NotCalibratedError(RuntimeError):
    """No decision threshold: run the evaluation and scripts/set_recognizer.py, or pass threshold=."""


class PalmRecognizer:
    def __init__(self, zone: str = "suite", algorithm: Optional[str] = None, threshold: Optional[float] = None,
                 config: Union[str, Path, None] = None):
        if zone not in ("suite", "vault"):
            raise ValueError("zone must be 'suite' or 'vault'")
        self.zone = zone
        cfg = yaml.safe_load(open(config or CONFIGS / "recognizer.yaml"))
        self.algorithm_name = algorithm or cfg["algorithm"]
        self._algo = get_algorithm(self.algorithm_name)
        self.score_type = self._algo.score_type
        if threshold is not None:
            self.threshold, self.status = float(threshold), "explicit threshold"
        elif algorithm is None or algorithm == cfg["algorithm"]:
            value = (cfg.get("thresholds") or {}).get(zone)
            self.threshold = None if value is None else float(value)
            self.status = cfg.get("status", "unknown")
        else:  # another algorithm than the configured one, without a threshold
            self.threshold, self.status = None, "not calibrated"
        self.calibration = cfg.get("calibration")

    def __repr__(self) -> str:
        return (f"PalmRecognizer(zone={self.zone!r}, algorithm={self.algorithm_name!r}, threshold={self.threshold}, "
                f"status={self.status!r})")

    # ------------------------------------------------------------------ templates

    def enroll(self, image: ImageLike, hand: str) -> Template:
        """Image (path or 8-bit grayscale array) -> template. Raises EnrollmentError."""
        if hand not in ("left", "right"):
            raise ValueError("hand must be 'left' or 'right'")
        try:
            img = load_gray(image) if isinstance(image, (str, Path)) else np.asarray(image, dtype=np.uint8)
            return self._algo.extract(img, hand, image_id=str(image) if isinstance(image, (str, Path)) else "")
        except ExtractionFailure as e:
            raise EnrollmentError(e.reason) from None

    def _template(self, probe: Probe, hand: str) -> Template:
        return probe if isinstance(probe, dict) else self.enroll(probe, hand)

    @staticmethod
    def save_template(template: Template, path: Union[str, Path]) -> None:
        np.savez_compressed(path, **template)

    @staticmethod
    def load_template(path: Union[str, Path]) -> Template:
        with np.load(path, allow_pickle=False) as z:
            return {k: z[k] for k in z.files}

    # ------------------------------------------------------------------ decisions

    def compare(self, a: Probe, b: Probe, hand: str = "left") -> float:
        """Score between two templates/images of the same hand, in the algorithm's scale."""
        return float(self._algo.compare(self._template(a, hand), self._template(b, hand)))

    def accepts(self, score: float) -> bool:
        if self.threshold is None:
            raise NotCalibratedError(
                f"{self.algorithm_name} has no calibrated threshold (status: {self.status}). "
                "Run Phase 4-6 and scripts/set_recognizer.py, or pass threshold=...")
        if not np.isfinite(score):
            return False
        return score < self.threshold if self.score_type == "distance" else score > self.threshold

    def verify(self, probe: Probe, enrolled: Probe, hand: str = "left") -> bool:
        """1:1 - does the probe match this enrolled template?"""
        return self.accepts(self.compare(probe, enrolled, hand))

    def identify(self, probe: Probe, gallery: Dict[str, Template], hand: str = "left") -> Optional[Tuple[str, float]]:
        """1:N - best match among the enrolled templates, or None if no one is accepted."""
        t = self._template(probe, hand)
        scores = {name: self.compare(t, g) for name, g in gallery.items()}
        if not scores:
            return None
        better = min if self.score_type == "distance" else max
        name = better(scores, key=scores.get)
        return (name, scores[name]) if self.accepts(scores[name]) else None
