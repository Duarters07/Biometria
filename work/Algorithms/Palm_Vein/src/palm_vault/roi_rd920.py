"""Palm ROI for full-hand images of the Rakinda RD920 (480 x 640, NIR, contactless).

The public datasets come with the palm ROI already cropped; the RD920 gives the whole hand at a
variable distance and rotation. This module turns one RD920 frame into the 128 x 128 ROI that
CompCode expects, normalising position, rotation and scale. Two methods share steps 1 and 2:

    1. Hand mask: Otsu threshold (the background is dark in NIR), largest component, holes filled.
    2. Palm centre: maximum of the distance transform (the point farthest from the hand border);
       its value r is the radius of the largest circle inside the palm, used as the scale.

    "valleys" (default, since 2026-12-09)
    3. Finger valleys: convexity defects of the hand contour deeper than 0.15 r and within 2 r of
       the palm centre. The valleys between the four fingers lie next to each other (gaps under
       0.9 r), the thumb valley lies apart: the longest run of close neighbours along the contour
       is kept (2 or 3 points). Without it (fingers closed) the frame is refused ("fingers_closed").
    4. The line through the first and last valley gives the rotation (as on PolyU). The ROI is a
       square of side 1.15 r centred 0.8 r below the valley midpoint, towards the palm.

    "centroid" (first version, kept for comparison)
    3. Orientation: remove a disk of 1.6 r around the centre; what is left is the fingers and,
       if visible, the wrist. The hand axis points from the palm centre to the fingers; with
       fewer than two separate fingers, from the wrist to the palm centre.
    4. Rotate so that the fingers point up and crop a square of side 1.3 r on the palm centre.

    roi, info = extract_roi(gray_uint8)                     # raises RoiError(reason)
    roi, info = extract_roi(gray_uint8, method="centroid")

On the 39 pilot frames (one volunteer) the valley method lowers the suite FNMR from 41.9 % to
17.2 % on the same 35 frames; 4 frames with closed fingers are refused. The capture asks the
user to spread the fingers, so a refusal costs a retry, not a false reject.

Scale and rotation are normalised; the left hand is not mirrored (genuine comparisons are always
between images of the same hand).
"""

from dataclasses import dataclass

import cv2
import numpy as np


class RoiError(Exception):
    """No usable palm in the frame. .reason is a short code."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class RoiInfo:
    center: tuple          # (x, y) palm centre in the original frame
    radius: float          # inscribed palm radius in pixels (scale)
    angle_deg: float       # rotation applied so that the fingers point up
    axis_from: str         # "valleys", "wrist" or "fingers": what gave the orientation
    side: int              # crop side in original pixels
    valleys: tuple = ()    # finger valley points (x, y) found, for drawing and pose hints


def hand_mask(img: np.ndarray) -> np.ndarray:
    blur = cv2.GaussianBlur(img, (7, 7), 0)
    _, m = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n < 2:
        raise RoiError("no_hand")
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    m = np.where(lab == k, 255, 0).astype(np.uint8)
    # fill holes
    inv = cv2.bitwise_not(m)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(inv, 4)
    h, w = m.shape
    for i in range(1, n):
        x, y, bw, bh, _ = stats[i]
        if x > 0 and y > 0 and x + bw < w and y + bh < h:
            m[lab == i] = 255
    return m


def palm_centre(mask: np.ndarray) -> tuple:
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    cy, cx = np.unravel_index(int(np.argmax(dist)), dist.shape)
    return int(cx), int(cy), float(dist[cy, cx])


def finger_valleys(mask: np.ndarray, cx: int, cy: int, r: float,
                   min_depth: float = 0.15, max_gap: float = 0.9):
    """Valleys between the four fingers (2 or 3 points, along the contour), or None."""
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)
    defects = cv2.convexityDefects(c, cv2.convexHull(c, returnPoints=False))
    if defects is None:
        return None
    cand = []
    for _, _, f, depth in defects[:, 0]:
        p = c[f, 0].astype(float)
        if depth / 256.0 > min_depth * r and np.hypot(p[0] - cx, p[1] - cy) < 2.0 * r:
            cand.append((f, p))
    cand.sort(key=lambda t: t[0])
    best = []
    for i in range(len(cand)):          # longest run of close neighbours (cyclic contour)
        run = [cand[i][1]]
        for j in range(1, len(cand)):
            q = cand[(i + j) % len(cand)][1]
            if np.linalg.norm(q - run[-1]) >= max_gap * r:
                break
            run.append(q)
        if len(run) > len(best):
            best = run
    return np.array(best) if 2 <= len(best) <= 3 else None


def extract_roi(img: np.ndarray, size: int = 128, method: str = "valleys") -> tuple:
    if method == "centroid":
        return extract_roi_centroid(img, size)
    if method != "valleys":
        raise ValueError(method)
    img = np.asarray(img, dtype=np.uint8)
    h, w = img.shape
    mask = hand_mask(img)
    if mask.sum() / 255 < 0.03 * h * w:
        raise RoiError("hand_too_small")
    cx, cy, r = palm_centre(mask)
    if r < 25:
        raise RoiError("palm_too_small")
    P = finger_valleys(mask, cx, cy, r)
    if P is None:
        raise RoiError("fingers_closed")
    u = (P[-1] - P[0]) / (np.linalg.norm(P[-1] - P[0]) + 1e-9)
    n = np.array([-u[1], u[0]])
    if np.dot(n, np.array([cx, cy]) - P.mean(0)) < 0:
        n = -n                                         # n points from the fingers into the palm
    ctr = P.mean(0) + 0.8 * r * n
    angle = -float(np.degrees(np.arctan2(n[0], n[1])))  # rotation that makes n point down
    rot = cv2.getRotationMatrix2D((float(ctr[0]), float(ctr[1])), angle, 1.0)
    upright = cv2.warpAffine(img, rot, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    side = int(round(1.15 * r))
    x0, y0 = int(ctr[0]) - side // 2, int(ctr[1]) - side // 2
    if x0 < 0 or y0 < 0 or x0 + side > w or y0 + side > h:
        raise RoiError("palm_at_border")
    roi = cv2.resize(upright[y0:y0 + side, x0:x0 + side], (size, size), interpolation=cv2.INTER_AREA)
    return roi, RoiInfo((int(ctr[0]), int(ctr[1])), r, angle, "valleys", side,
                        tuple(tuple(int(v) for v in p) for p in P))


def extract_roi_centroid(img: np.ndarray, size: int = 128, side_factor: float = 1.3) -> tuple:
    img = np.asarray(img, dtype=np.uint8)
    h, w = img.shape
    mask = hand_mask(img)
    if mask.sum() / 255 < 0.03 * h * w:
        raise RoiError("hand_too_small")

    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    cy, cx = np.unravel_index(int(np.argmax(dist)), dist.shape)
    r = float(dist[cy, cx])
    if r < 25:
        raise RoiError("palm_too_small")

    # outside a disk of 1.6 r: wrist (touches the border) and fingers (the rest)
    yy, xx = np.mgrid[0:h, 0:w]
    outer = (mask > 0) & ((xx - cx) ** 2 + (yy - cy) ** 2 > (1.6 * r) ** 2)
    n, lab, stats, cents = cv2.connectedComponentsWithStats(outer.astype(np.uint8), 8)
    border = np.zeros_like(outer)
    border[:3, :] = border[-3:, :] = border[:, :3] = border[:, -3:] = True
    wrist, fingers = [], []
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < 0.02 * np.pi * r * r:
            continue
        touch = int(np.count_nonzero(border & (lab == i)))
        (wrist if touch > 0.9 * r else fingers).append(i)  # a wrist is wider than a finger
    if len(fingers) >= 2 or (fingers and not wrist):
        # separate fingers are the most reliable cue (the wrist is often out of the frame)
        pts = np.concatenate([np.argwhere(lab == i) for i in fingers])
        v = np.array([pts[:, 1].mean() - cx, pts[:, 0].mean() - cy])
        axis_from = "fingers"
    elif wrist:
        k = max(wrist, key=lambda i: stats[i, cv2.CC_STAT_AREA])
        v = np.array([cx - cents[k][0], cy - cents[k][1]])
        axis_from = "wrist"
    else:
        raise RoiError("no_orientation")
    v = v / (np.linalg.norm(v) + 1e-9)

    # rotate so that v points up (0, -1)
    angle = float(np.degrees(np.arctan2(v[0], -v[1])))
    rot = cv2.getRotationMatrix2D((float(cx), float(cy)), angle, 1.0)
    upright = cv2.warpAffine(img, rot, (w, h), flags=cv2.INTER_LINEAR, borderValue=0)
    side = int(round(side_factor * r))
    x0, y0 = int(cx) - side // 2, int(cy) - side // 2
    if x0 < 0 or y0 < 0 or x0 + side > w or y0 + side > h:
        raise RoiError("palm_at_border")
    crop = upright[y0:y0 + side, x0:x0 + side]
    roi = cv2.resize(crop, (size, size), interpolation=cv2.INTER_AREA)
    return roi, RoiInfo((int(cx), int(cy)), r, angle, axis_from, side)
