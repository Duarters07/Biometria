# Iris Recognition - Algorithms

This folder contains the iris recognition work for the High-Security Vault. The vault grants access only when the left iris, the right iris and the palm vein all match, and every error rate behind that design (FMR 3e-5 and FNMR 0.78 % per eye) is a placeholder taken from the literature. The goal here is to run existing open-source iris algorithms on public NIR databases and compare them, so that Report 2 rests on measured DET curves and we have an independent reference to audit the commercial reader's datasheet (C-05). The algorithms are used as published; our code prepares the data, runs them and computes the statistics.

## Scope after the suite correction

Every requirement in [`docs/00_Requirements.md`](docs/00_Requirements.md) is derived from the vault. Report 1, `work/Markdowns/02_*` and `03_*` still describe the old iris-at-the-suite design and have not yet been updated.

## Documents

| #  | Document                                        | Content                                                              |
|----|-------------------------------------------------|----------------------------------------------------------------------|
| 00 | [Requirements](docs/00_Requirements.md)         | What the iris comparator must achieve, derived from the vault budget |
| 01 | [Dataset Audit](docs/01_Dataset_Audit.md)       | Independent check of the iris datasets in `work/datasets/README.md`  |
| 02 | [Algorithms](docs/02_Algorithms.md)             | Candidate algorithms with links, results on our datasets, choice     |
| 04 | [Plan](docs/04_Plan.md)                         | Algorithm management, phases with checks, choice, final deliverable  |

## Layout

The algorithms (open-iris, HDBIF, ArcIris) are external: open-iris is installed with pip, the CVRL code and weights are fetched into `third_party/`. Each one is wrapped by an adapter with the same interface, so the algorithm is chosen in a config file or on the command line. Our package is called `iris_vault` because open-iris already uses the import name `iris`. Full target layout and phases in [`docs/04_Plan.md`](docs/04_Plan.md).

```bash
Iris/
|-- README.md             this file
|-- pyproject.toml        Python 3.10 environment and dependencies
|-- docs/                 requirements, dataset audit, algorithms, plan
|-- configs/              datasets.yaml, algorithms.yaml, protocol.yaml, experiments.yaml,
|                         reference_results.yaml, recognizer.yaml
|-- src/iris_vault/
|   |-- datasets/         one reader per dataset -> manifest
|   |-- algorithms/       adapter interface + one adapter per algorithm
|   |-- protocol/         dev/test split, genuine and impostor pairs
|   |-- scoring/          parallel comparison -> score files
|   |-- evaluation/       metrics (EER, FNMR at FMR, d', bootstrap CIs), plots, validation, choice
|   `-- recognizer.py     IrisRecognizer: the chosen algorithm, ready to use
|-- scripts/              download_datasets, fetch_algorithms, run_all
|-- tests/
|-- protocols/            person -> split files and pair hashes (small, committed)
|-- third_party/          git-ignored: CVRL code and weights
|-- data/                 git-ignored: the datasets
|-- cache/                git-ignored: templates
`-- results/              git-ignored, except figures/tables used in the reports
```

## Setup

open-iris pins `numpy==1.24.4` and `onnxruntime==1.16.3`, which only exist up to **Python 3.11**. Two of its pins are overridden in `pyproject.toml`: `opencv-python` 4.7.0.68 was yanked from PyPI (replaced by 4.7.0.72), and `onnxruntime` 1.16.3 fails to load on glibc >= 2.41 with "cannot enable executable stack" (replaced by 1.19.2). The `No module named 'pycuda'` message on import is expected: open-iris falls back to the CPU version. The system Python (3.14) cannot install it, so use a separate 3.10 environment:

```bash
# once: install uv (user-level Python version manager)
curl -LsSf https://astral.sh/uv/install.sh | sh

# from work/Algorithms/Iris/
uv venv --python 3.10 .venv
source .venv/bin/activate
uv pip install -e ".[dev,cvrl]"          # cvrl = PyTorch CPU + gdown, for HDBIF and ArcIris

python scripts/fetch_algorithms.py       # CVRL code (fixed commit) + weights -> third_party/ (~440 MB)
python scripts/check_algorithms.py       # Phase 0 check: every algorithm on the CVRL sample images
python scripts/download_datasets.py      # Phase 1: the 4 datasets -> data/ (~800 MB, no login needed)
python scripts/build_manifest.py         # Phase 2: read, check and deduplicate -> results/manifests/
python scripts/make_pairs.py             # Phase 3: dev/test split + genuine/impostor pairs -> results/pairs/
python scripts/run_experiments.py        # Phase 4: templates + scores for every algorithm x dataset (hours; resumable)
python scripts/evaluate.py               # Phases 5-6: tables, DET + score plots, validation, choice -> results/evaluation/
python scripts/export_scores_csv.py      # optional: scores as CSV (e.g. for MATLAB)
pytest -q                                # unit tests
```

Choosing an algorithm in code:

```python
from iris_vault.algorithms.registry import available, get_algorithm

available()                                  # ['open_iris', 'hdbif', 'arciris']
algo = get_algorithm("hdbif")                # one CVRL method per process
t1 = algo.extract_file("eye1.png", "left")   # template, or raises ExtractionFailure (FTA)
t2 = algo.extract_file("eye2.png", "left")
algo.compare(t1, t2)                         # distance: lower = more similar
```

## Data policy

- **No image goes into git.** The CASIA licence forbids redistribution, and the files are large. Databases live in a local, git-ignored folder and the path is set in `configs/`.
- The official CASIA site (`biometrics.idealtest.org`) is offline, so the CASIA datasets come from the Kaggle copies listed in `work/datasets/README.md`. They are used for research only and never redistributed.
- Cite every database in the reports as its licence requires.
