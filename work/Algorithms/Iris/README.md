# Iris Recognition - Algorithms

This folder contains the iris recognition work for the High-Security Vault. The vault fuses the left iris, the right iris and the palm vein at score level (weighted sum with a floor per trait, `scripts/fuse_vault.py`); in Report 1 and Report 2 it was a decision-level AND whose error rates (FMR 3e-5 and FNMR 0.78 % per eye) were placeholders taken from the literature. The goal here is to run existing open-source iris algorithms on public NIR databases and compare them, so that Report 2 rests on measured DET curves and we have an independent reference to audit the commercial reader's datasheet (C-05). The algorithms are used as published; our code prepares the data, runs them and computes the statistics.

**Result:** ArcIris is chosen (FNMR 7.44 % per eye at FMR 3e-5 on CASIA-Thousand, 0 % FTA, 0.1 s per image). It misses the 1.80 % limit of the AND design (Report 2: vault FRR 4.07 % with 2 retries). With score-level fusion (Report 3) the vault FRR is 6.35 % in one try and 0.91 % with 2 retries, at a vault FAR of 4.8e-10 (`work/Measurements/fusion/fusion.md`). Numbers and reasons in [`docs/01_Algorithms.md`](docs/01_Algorithms.md#4-results-on-our-datasets).

## Scope after the suite correction

Every requirement in [`docs/00_Requirements.md`](docs/00_Requirements.md) is derived from the vault. Report 1 describes the old iris-at-the-suite design; `work/Markdowns/02_*` keeps it as history with an update note, and `03_Architecture_Diagram.md` shows the current design.

## Documents

| #  | Document                                        | Content                                                              |
|----|-------------------------------------------------|----------------------------------------------------------------------|
| 00 | [Requirements](docs/00_Requirements.md)         | What the iris algorithm must achieve, and how it is chosen           |
| 01 | [Algorithms](docs/01_Algorithms.md)             | Candidate algorithms with links, results on our datasets, choice     |
| 02 | [Overview](docs/02_Overview.md)                 | What all of this does, in plain words (start here)                   |
| 03 | [How to run](docs/03_How_To_Run.md)             | Setup, every command, how to know it worked, what goes in results/   |

## Layout

The algorithms (open-iris, HDBIF, ArcIris) are external: open-iris is installed with pip, the CVRL code and weights are fetched into `third_party/`. Each one is wrapped by an adapter with the same interface, so the algorithm is chosen in a config file or on the command line. Our package is called `iris_vault` because open-iris already uses the import name `iris`. Every command and phase in [`docs/03_How_To_Run.md`](docs/03_How_To_Run.md).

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
|-- scripts/              one script per phase (fetch, download, manifest, pairs, run, evaluate, set)
|-- protocols/            pairs.sha256: hash of every pair list (same pairs for everyone)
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
uv pip install -e ".[cvrl]"              # cvrl = PyTorch CPU + gdown, for HDBIF and ArcIris

python scripts/fetch_algorithms.py       # CVRL code (fixed commit) + weights -> third_party/ (~440 MB)
python scripts/download_datasets.py      # Phase 1: the 4 datasets -> data/ (~800 MB, no login needed)
python scripts/build_manifest.py         # Phase 2: read, check and deduplicate -> results/manifests/
python scripts/make_pairs.py             # Phase 3: dev/test split + genuine/impostor pairs -> results/pairs/
python scripts/run_experiments.py        # Phase 4: templates + scores for every algorithm x dataset (hours; resumable)
python scripts/evaluate.py               # Phases 5-6: tables, DET + score plots, validation, choice -> results/evaluation/
python scripts/set_recognizer.py         # Phase 7: chosen algorithm + threshold -> configs/recognizer.yaml
python scripts/retry_analysis.py         # vault FRR with 0, 1, 2 retries -> results/evaluation/retry.md
```

## Using the chosen algorithm

The final deliverable is `IrisRecognizer`: the algorithm and threshold chosen by the evaluation, loaded from `configs/recognizer.yaml` (ArcIris, distance threshold 1.2068, `status: calibrated`).

```python
from iris_vault import IrisRecognizer

rec = IrisRecognizer()                          # configs/recognizer.yaml
t1 = rec.enroll("eye_a.png", eye="left")        # template; EnrollmentError(.reason) if it fails
t2 = rec.enroll("eye_b.png", eye="left")
rec.compare(t1, t2)                             # score (distance: lower = more similar, accepted below 1.2068)
rec.verify(t2, t1)                              # True / False at the chosen threshold (1:1)
rec.identify(t2, {"ceo": t1, "cfo": t3})        # best match or None (1:N)
rec.save_template(t1, "ceo_left.npz")           # templates can be stored and reloaded
```

Any evaluated algorithm can also be used directly, e.g. `IrisRecognizer(algorithm="hdbif", threshold=0.33)`, or at a lower level through `iris_vault.algorithms.registry.get_algorithm("hdbif")`.

## Data policy

- **No image goes into git.** The CASIA licence forbids redistribution, and the files are large. Databases live in a local, git-ignored folder and the path is set in `configs/`.
- The official CASIA site (`biometrics.idealtest.org`) is offline, so the CASIA datasets come from the Kaggle copies listed in `work/datasets/README.md`. They are used for research only and never redistributed.
- Cite every database in the reports as its licence requires.
