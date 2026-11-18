"""Adapter for HDBIF (CVRL, Notre Dame), used exactly as in its hdbif.py example.

Pipeline: resize to 640x480 -> segmentation mask + circle regression (CNNs) -> rubber sheet
-> human-driven BSIF filters -> binary code. Comparison: masked fractional Hamming distance
with rotation search (matchCodesEfficient).
"""

import numpy as np
from PIL import Image

from .base import ExtractionFailure, IrisAlgorithm, Template
from .cvrl import load_cvrl, quiet


class HDBIF(IrisAlgorithm):
    name = "hdbif"
    score_type = "distance"

    def __init__(self, method_dir: str, cfg_file: str = "cfg.yaml"):
        self.rec = load_cvrl(method_dir, cfg_file, ("mask_model_path", "circle_model_path", "recog_bsif_dir"))

    def extract(self, image: np.ndarray, eye: str, image_id: str = "") -> Template:
        with quiet():
            im = self.rec.fix_image(Image.fromarray(image, "L"))
            mask, pupil_xyr, iris_xyr = self.rec.segment_and_circApprox(im)
            im_polar, mask_polar = self.rec.cartToPol_torch(im, mask, pupil_xyr, iris_xyr)
            if im_polar is None:
                raise ExtractionFailure("no_circles")
            if not np.any(mask_polar > 127):
                raise ExtractionFailure("empty_iris_mask")
            codes = self.rec.extractCode(im_polar)
        # One code per filter size (a single size in the default config)
        return {**{f"code_{i}": c for i, c in enumerate(codes)}, "mask": mask_polar}

    def compare(self, t1: Template, t2: Template) -> float:
        n = sum(1 for k in t1 if k.startswith("code_"))
        codes1 = [t1[f"code_{i}"] for i in range(n)]
        codes2 = [t2[f"code_{i}"] for i in range(n)]
        with quiet():
            score, _shift = self.rec.matchCodesEfficient(codes1, codes2, t1["mask"], t2["mask"])
        return float(score)  # inf when the masks do not overlap
