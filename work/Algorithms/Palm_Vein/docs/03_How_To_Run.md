# 03 - How to run and test everything

Every command is run from `work/Algorithms/Palm_Vein/` with the environment active (`source .venv/bin/activate`). Each step writes to disk and skips work already done.

## 1. One-time setup (about 5 minutes)

```bash
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -e .
python scripts/fetch_algorithms.py       # bob.bio.vein files -> third_party/  ("4 files recorded")
python scripts/download_datasets.py      # MMU palm vein (1.3 GB), PolyU NIR + CASIA 940 (15 MB) -> data/
```

## 2. The steps

| Phase | Command | What it does | Time | It worked if |
|-------|---------|--------------|------|--------------|
| 2 | `python scripts/build_manifest.py` | Reads the palm ROIs, checks counts, removes copies | seconds | 3 lines `[OK]` (mmu_palm 1 959, polyu_nir 6 000, casia_ms940 561 images) |
| 3 | `python scripts/make_pairs.py` | dev/test split by person, genuine / impostor pairs | seconds | 5 lines `[OK]`, same hashes as `protocols/pairs.sha256` |
| 4 | `python scripts/run_experiments.py` | Templates and scores for the 4 algorithms | ~15-30 min | final table: `separated True`, `unexpected errors 0` |
| 5-6 | `python scripts/evaluate.py` | Tables, DET and score figures, choice | minutes | `selection.md` names the chosen algorithm |
| 7 | `python scripts/set_recognizer.py` | Chosen algorithm + suite and vault thresholds -> `configs/recognizer.yaml` | seconds | `status: calibrated` |
| - | `python scripts/retry_analysis.py` | Suite and vault FRR with 0, 1, 2 retries | seconds | writes `results/evaluation/retry.md` |

Measured on one image: Maximum Curvature ~0.37 s, Wide Line Detector ~0.09 s, LBP ~0.01 s to extract; a Miura comparison ~1.3 ms, an LBP comparison ~0.04 ms.

CompCode (measured on synthetic 150 px images, one thread): ~2 ms to extract, ~0.9 ms per comparison (81 translations).

Check CompCode without any dataset: `python scripts/smoke_compcode.py` (synthetic vein-like images; tests that the code runs and separates; says nothing about real accuracy).

Quick test with the fastest algorithm only: `python scripts/run_experiments.py --algorithm lbp`, then `python scripts/evaluate.py --bootstrap 0`.

## 3. What goes into `results/`

Same structure as the iris work (see `work/Algorithms/Iris/docs/03_How_To_Run.md`):

| Folder / file | What it contains |
|---------------|------------------|
| `manifests/mmu_palm.csv`, `_dropped.csv` | Images used, and every file not used with the reason |
| `pairs/mmu_palm_{dev,test}.npz` | The pairs to compare (same for all algorithms) |
| `extraction/<algorithm>_mmu_palm.csv` | Per image: ok / failed, reason, time |
| `scores/<algorithm>/mmu_palm_{dev,test}.npz` | One score per pair |
| `evaluation/comparison.md` | EER, FNMR at FMR 1e-3, 1e-4 and 8.3e-6, CIs, d' |
| `evaluation/operating_point.csv` | Suite and vault thresholds (dev) and error rates (test) |
| `evaluation/selection.md` | Chosen algorithm and why |
| `evaluation/retry.md` | Suite and vault FRR with retries |
| `evaluation/figures/` | DET curves and score distributions |

## 4. Feeding the vault

After `retry_analysis.py`, put the vault palm FNMR (no retry) into `PALM_FNMR` in `work/Algorithms/Iris/scripts/retry_analysis.py` and run it again: the vault FRR is then fully measured.
