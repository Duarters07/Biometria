"""Texture baseline: Local Binary Pattern histograms + histogram intersection.

LBP histograms are the texture family of palm vein recognition (the VERA PalmVein baseline of
Tome & Marcel 2015 uses LBP histograms with histogram intersection). The LBP operator is
scikit-image's implementation; the configuration below (CLAHE, uniform LBP with 8 neighbours at
radius 2, a grid of blocks, intersection averaged over blocks) is ours, not a reproduction of the
paper's exact settings.

Score: mean histogram intersection over the blocks, between 0 and 1, higher = more similar.
"""

import cv2
import numpy as np
from skimage.feature import local_binary_pattern

from .base import ExtractionFailure, PalmAlgorithm, Template


class LBPHistogram(PalmAlgorithm):
    name = "lbp"
    score_type = "similarity"

    def __init__(self, size: int = 128, points: int = 8, radius: int = 2, grid: int = 8, clahe_clip: float = 2.0):
        self.size, self.points, self.radius, self.grid = int(size), int(points), int(radius), int(grid)
        self.clahe = cv2.createCLAHE(clipLimit=float(clahe_clip), tileGridSize=(8, 8))
        self.bins = self.points * (self.points - 1) + 3  # non-rotation-invariant uniform patterns

    def extract(self, image: np.ndarray, hand, image_id: str = "") -> Template:
        img = cv2.resize(image, (self.size, self.size), interpolation=cv2.INTER_AREA)
        if img.std() < 1:
            raise ExtractionFailure("flat_image")
        codes = local_binary_pattern(self.clahe.apply(img), self.points, self.radius, method="nri_uniform")
        step = self.size // self.grid
        hists = []
        for r in range(self.grid):
            for c in range(self.grid):
                block = codes[r * step:(r + 1) * step, c * step:(c + 1) * step]
                h, _ = np.histogram(block, bins=self.bins, range=(0, self.bins))
                hists.append(h / max(h.sum(), 1))
        return {"hist": np.asarray(hists, dtype=np.float32)}

    def compare(self, t1: Template, t2: Template) -> float:
        return float(np.minimum(t1["hist"], t2["hist"]).sum(axis=1).mean())
