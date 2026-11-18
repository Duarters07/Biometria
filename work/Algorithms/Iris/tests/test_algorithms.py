"""Tests for the algorithm layer (Phase 0). Run from work/Algorithms/Iris/: pytest -q"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_py(code: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT)


def test_registry_lists_the_three_algorithms():
    from iris_vault.algorithms.registry import available

    assert available() == ["open_iris", "hdbif", "arciris"]


def test_open_iris_does_not_import_torch():
    r = run_py("from iris_vault.algorithms.registry import get_algorithm; import sys; "
               "get_algorithm('open_iris'); print('torch' in sys.modules)")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines()[-1] == "False"


def test_two_cvrl_methods_in_one_process_are_refused():
    r = run_py("from iris_vault.algorithms.registry import get_algorithm; "
               "get_algorithm('hdbif'); get_algorithm('arciris')")
    assert r.returncode != 0
    assert "one algorithm per process" in r.stderr


def test_every_algorithm_passes_the_sample_check():
    r = subprocess.run([sys.executable, "scripts/check_algorithms.py"], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr
