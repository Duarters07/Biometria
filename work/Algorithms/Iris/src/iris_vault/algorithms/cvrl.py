"""Shared loading for the CVRL methods (HDBIF, ArcIris) from third_party/.

Each CVRL method ships its own top-level package called `modules`, so two of them cannot be
imported in the same Python process. The loader refuses that case explicitly instead of
silently mixing code from two methods. Run one algorithm per process.
"""

import contextlib
import io
import sys
from pathlib import Path

import yaml

from ..paths import ROOT


def load_cvrl(method_dir: str, cfg_file: str, path_keys: tuple):
    """Import `modules.irisRecognition` from method_dir and build it with its config.

    path_keys: config entries holding relative paths ("./models/..."), made absolute here so the
    method works from any working directory.
    """
    method_dir = (ROOT / method_dir).resolve()
    if not (method_dir / "modules").is_dir():
        raise FileNotFoundError(f"{method_dir} not found. Run: python scripts/fetch_algorithms.py")

    loaded = sys.modules.get("modules")
    if loaded is not None and Path(list(loaded.__path__)[0]).resolve() != method_dir / "modules":
        raise RuntimeError("Another CVRL method is already loaded in this process. Run one algorithm per process.")

    if str(method_dir) not in sys.path:
        sys.path.insert(0, str(method_dir))
    from modules.irisRecognition import irisRecognition  # noqa: E402  (CVRL code)

    cfg = yaml.safe_load(open(method_dir / cfg_file))
    for key in path_keys:
        value = cfg[key]
        absolute = str((method_dir / value).resolve())
        cfg[key] = absolute + "/" if value.endswith("/") else absolute  # keep trailing slash (string concatenation in CVRL code)
    cfg["cuda"] = False

    with quiet():
        return irisRecognition(cfg)


@contextlib.contextmanager
def quiet():
    """CVRL code prints progress and quality messages; keep them out of our output."""
    with contextlib.redirect_stdout(io.StringIO()):
        yield
