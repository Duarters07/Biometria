"""Adapter for open-iris (Worldcoin), used exactly as published.

Pipeline: learned segmentation -> rubber-sheet normalisation -> Gabor filters -> binary
iris code + mask. Comparison: fractional Hamming distance with rotation search.
"""

from typing import Optional

import numpy as np

from .base import ExtractionFailure, IrisAlgorithm, Template


class OpenIris(IrisAlgorithm):
    name = "open_iris"
    score_type = "distance"

    def __init__(self, pipeline_config: Optional[str] = None, matcher: Optional[dict] = None):
        import iris  # imported here so other algorithms do not pay for it

        self._iris = iris
        # None = the default configuration shipped with open-iris (the one benchmarked in the paper)
        config = open(pipeline_config).read() if pipeline_config else None
        self.pipeline = iris.IRISPipeline(config=config)
        self.matcher = iris.HammingDistanceMatcher(**(matcher or {}))

    def extract(self, image: np.ndarray, eye: str, image_id: str = "") -> Template:
        out = self.pipeline(self._iris.IRImage(img_data=image, image_id=image_id or "img", eye_side=eye))
        if out.get("error"):
            raise ExtractionFailure(out["error"].get("error_type", "unknown_error"))
        t = out["iris_template"]
        return {
            "iris_codes": np.stack(t.iris_codes),
            "mask_codes": np.stack(t.mask_codes),
            "version": np.array(t.iris_code_version),
        }

    def _to_template(self, t: Template):
        return self._iris.IrisTemplate(
            iris_codes=list(t["iris_codes"]),
            mask_codes=list(t["mask_codes"]),
            iris_code_version=str(t["version"]),
        )

    def compare(self, t1: Template, t2: Template) -> float:
        return float(self.matcher.run(self._to_template(t1), self._to_template(t2)))
