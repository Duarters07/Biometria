"""Adapter for ArcIris (CVRL, Notre Dame), used exactly as in its arciris.py example.

Pipeline: resize to 640x480 -> circle regression (CNN) -> quality check -> rubber sheet ->
ResNet100 trained with ArcFace loss -> real-valued vector. Comparison: angular distance
acos(cosine) in radians (0 = identical, pi = opposite).
"""

import numpy as np
from PIL import Image

from .base import ExtractionFailure, IrisAlgorithm, Template
from .cvrl import load_cvrl, quiet


class ArcIris(IrisAlgorithm):
    name = "arciris"
    score_type = "distance"

    def __init__(self, method_dir: str, cfg_file: str = "cfg_baseline.yaml"):
        self.rec = load_cvrl(method_dir, cfg_file, ("circle_model_path", "nn_model_path"))

    def extract(self, image: np.ndarray, eye: str, image_id: str = "") -> Template:
        with quiet():
            im = self.rec.fix_image(Image.fromarray(image, "L"))
            pupil_xyr, iris_xyr = self.rec.circApprox(im)
            if not self.rec.checkQuality(pupil_xyr, iris_xyr):
                raise ExtractionFailure("quality_check")
            im_polar = self.rec.cartToPol_torch(im, pupil_xyr, iris_xyr)
            vector = self.rec.extractVector(im_polar)
        return {"vector": np.asarray(vector, dtype=np.float32)}

    def compare(self, t1: Template, t2: Template) -> float:
        v1, v2 = t1["vector"], t2["vector"]
        cos = float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)))
        return float(np.arccos(np.clip(cos, -1.0, 1.0)))  # same as CVRL matchVectors, clipped against rounding
