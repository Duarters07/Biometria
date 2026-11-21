"""Build an algorithm by name from configs/algorithms.yaml.

Adapters are imported lazily, so asking for one algorithm never imports the others' code.
"""

import importlib
from typing import Dict, List, Optional

import yaml

from ..paths import CONFIGS
from .base import PalmAlgorithm


def _load_config(path=None) -> Dict[str, dict]:
    return yaml.safe_load(open(path or CONFIGS / "algorithms.yaml"))["algorithms"]


def available(config_path=None) -> List[str]:
    return list(_load_config(config_path))


def get_algorithm(name: str, config_path=None, **overrides) -> PalmAlgorithm:
    config = _load_config(config_path)
    if name not in config:
        raise KeyError(f"Unknown algorithm '{name}'. Available: {', '.join(config)}")
    entry = config[name]
    module_name, class_name = entry["adapter"].split(":")
    cls = getattr(importlib.import_module(module_name), class_name)
    params: Optional[dict] = {**(entry.get("params") or {}), **overrides}
    return cls(**params)
