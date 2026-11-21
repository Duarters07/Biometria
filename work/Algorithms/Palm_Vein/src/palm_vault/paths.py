"""Project paths, resolved from this file so scripts work from any working directory."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # work/Algorithms/Palm_Vein/
CONFIGS = ROOT / "configs"
DATA = ROOT / "data"
THIRD_PARTY = ROOT / "third_party"
CACHE = ROOT / "cache"
RESULTS = ROOT / "results"
