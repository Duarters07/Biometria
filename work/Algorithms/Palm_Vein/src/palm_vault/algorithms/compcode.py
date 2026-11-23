"""Competitive Code (CompCode): Gabor orientation codes + angular (Hamming) distance.

Reimplemented from the paper, there is no public palm vein implementation:
    A. W.-K. Kong and D. Zhang, "Competitive Coding Scheme for Palmprint Verification",
    ICPR 2004.

What the paper does, and what this adapter does the same way:
    1. Filter the ROI with the real part of 6 Gabor filters, orientations j*pi/6 (j = 0..5),
       using the neurophysiology-based Gabor of Lee (1996) with zero DC.
    2. Competitive rule: at every pixel keep the orientation with the MINIMUM response
       (lines - palm lines there, veins here - are darker than their surroundings).
    3. Store the winning index (0..5) as 3 bits chosen so that the Hamming distance between two
       codes equals their angular distance (0..3): 000, 001, 011, 111, 110, 100.
    4. Subsample the code map (every `step` pixels: 128 -> 32 x 32 as in the paper).
    5. Distance = mean angular distance over the valid pixels / 3, in [0, 1], minimum over small
       translations. Unrelated codes give about 0.5, like IrisCode.

What is ours (adaptation to palm vein, documented in configs/algorithms.yaml):
    - CLAHE before filtering, to even out the NIR illumination.
    - Filter scale `omega` chosen for vein width on a 128 px ROI (wavelength ~16 px), not the
      palmprint value. To be tuned on the dev split only.
    - Optional mask of weak-orientation pixels (`mask_quantile`, 0 = off).

Score type: distance (lower = more similar). The binary template is what makes a binomial fit
of the impostor tail and a keyed bit permutation (cancelable template) possible.
"""

import cv2
import numpy as np

from .base import ExtractionFailure, PalmAlgorithm, Template

# index -> 3 bits; Hamming distance between rows = min(|i - j|, 6 - |i - j|)
_BITS = np.array([[0, 0, 0], [0, 0, 1], [0, 1, 1], [1, 1, 1], [1, 1, 0], [1, 0, 0]], dtype=np.uint8)


def lee_gabor(size: int, omega: float, theta: float, delta: float) -> np.ndarray:
    """Real part of Lee's 2-D Gabor (as used by CompCode), zero DC, `size` x `size`."""
    kappa = np.sqrt(2 * np.log(2)) * (2 ** delta + 1) / (2 ** delta - 1)
    r = size // 2
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float64)
    xr = x * np.cos(theta) + y * np.sin(theta)
    yr = -x * np.sin(theta) + y * np.cos(theta)
    envelope = omega / (np.sqrt(2 * np.pi) * kappa) * np.exp(-(omega ** 2) / (8 * kappa ** 2) * (4 * xr ** 2 + yr ** 2))
    k = envelope * (np.cos(omega * xr) - np.exp(-(kappa ** 2) / 2))
    return k - k.mean()  # remove the residual DC left by the finite window


class CompetitiveCode(PalmAlgorithm):
    name = "compcode"
    score_type = "distance"

    def __init__(self, size: int = 128, kernel: int = 35, omega: float = 0.4, delta: float = 1.5,
                 step: int = 4, shift: int = 4, clahe_clip: float = 2.0, mask_quantile: float = 0.0,
                 min_overlap: float = 0.5):
        self.size, self.step, self.shift = int(size), int(step), int(shift)
        self.mask_quantile, self.min_overlap = float(mask_quantile), float(min_overlap)
        kernel = int(kernel) | 1  # odd size
        self.filters = [lee_gabor(kernel, float(omega), j * np.pi / 6, float(delta)) for j in range(6)]
        self.clahe = cv2.createCLAHE(clipLimit=float(clahe_clip), tileGridSize=(8, 8)) if clahe_clip > 0 else None

    def extract(self, image: np.ndarray, hand, image_id: str = "") -> Template:
        img = cv2.resize(image, (self.size, self.size), interpolation=cv2.INTER_AREA)
        if img.std() < 1:
            raise ExtractionFailure("flat_image")
        if self.clahe is not None:
            img = self.clahe.apply(img)
        f = img.astype(np.float64)
        # even-symmetric kernels: correlation (filter2D) == convolution
        resp = np.stack([cv2.filter2D(f, cv2.CV_64F, k, borderType=cv2.BORDER_REFLECT) for k in self.filters])
        o = self.step // 2
        resp = resp[:, o::self.step, o::self.step]
        code = np.argmin(resp, axis=0)
        mask = np.ones(code.shape, dtype=bool)
        if self.mask_quantile > 0:
            strength = resp.mean(axis=0) - resp.min(axis=0)  # how much the winner stands out
            mask = strength > np.quantile(strength, self.mask_quantile)
        if mask.mean() < self.min_overlap:
            raise ExtractionFailure("weak_texture")
        return {"bits": _BITS[code], "mask": mask.astype(np.uint8)}

    def compare(self, t1: Template, t2: Template) -> float:
        b1, b2 = t1["bits"].astype(bool), t2["bits"].astype(bool)
        m1, m2 = t1["mask"].astype(bool), t2["mask"].astype(bool)
        h, w = m1.shape
        need = self.min_overlap * h * w
        best = np.inf
        for dy in range(-self.shift, self.shift + 1):
            r1, r2 = slice(max(0, dy), h + min(0, dy)), slice(max(0, -dy), h + min(0, -dy))
            for dx in range(-self.shift, self.shift + 1):
                c1, c2 = slice(max(0, dx), w + min(0, dx)), slice(max(0, -dx), w + min(0, -dx))
                valid = m1[r1, c1] & m2[r2, c2]
                n = int(valid.sum())
                if n < need:
                    continue
                diff = (b1[r1, c1] != b2[r2, c2]).sum(axis=-1)
                d = float(diff[valid].sum()) / (3.0 * n)
                if d < best:
                    best = d
        return best if np.isfinite(best) else float("nan")
