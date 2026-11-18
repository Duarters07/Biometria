"""Common interface for every iris algorithm.

The rest of the code (scoring, evaluation, IrisRecognizer) only talks to this interface,
so any algorithm can be swapped by name without touching anything else.

A template is a plain dict of numpy arrays, so it can be cached with numpy.savez for any
algorithm.
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Literal, Union

import cv2
import numpy as np

Template = Dict[str, np.ndarray]
Eye = Literal["left", "right"]


class ExtractionFailure(Exception):
    """The algorithm could not produce a template from the image (counted as FTA).

    `reason` is a short label (e.g. "quality_pupil_iris_ratio", "SegmentationError") used
    to report why images fail.
    """

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class IrisAlgorithm(ABC):
    #: Name used in configs and on the command line.
    name: str = ""
    #: "distance": lower score = more similar. "similarity": higher score = more similar.
    score_type: Literal["distance", "similarity"] = "distance"

    @abstractmethod
    def extract(self, image: np.ndarray, eye: Eye, image_id: str = "") -> Template:
        """8-bit grayscale image (H x W) -> template. Raises ExtractionFailure."""

    @abstractmethod
    def compare(self, t1: Template, t2: Template) -> float:
        """Score between two templates of the same eye. Non-finite = comparison failed."""

    def extract_file(self, path: Union[str, Path], eye: Eye) -> Template:
        return self.extract(load_gray(path), eye, image_id=str(path))


def load_gray(path: Union[str, Path]) -> np.ndarray:
    """Read any image file as 8-bit grayscale. Raises ExtractionFailure if unreadable."""
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ExtractionFailure("unreadable_file")
    return img
