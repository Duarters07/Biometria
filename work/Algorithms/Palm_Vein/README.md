# Palm Vein Recognition - Algorithms

This folder contains the palm vein work for both zones. Palm vein is the only modality of the **Executive Suite** (after the correction of Presentation 1) and the third factor of the **Vault** (left iris AND right iris AND palm vein). The goal is the same as for the iris: run existing open-source palm vein algorithms on a public NIR database, compare them with statistics, choose one and leave it ready to use. The code is the iris pipeline (`work/Algorithms/Iris`) adapted to palm vein; the algorithms are used as published.

## Documents

| #  | Document                                         | Content                                                   |
|----|--------------------------------------------------|-----------------------------------------------------------|
| 00 | [Requirements](docs/00_Requirements.md)          | What the algorithm must achieve in each zone, how it is chosen |
| 01 | [Algorithms](docs/01_Algorithms.md)              | Candidates with links, the 4 selected, the dataset         |
| 03 | [How to run](docs/03_How_To_Run.md)              | Setup, every command, what goes in results/                |
| 04 | [Status](docs/04_Status.md)                      | What is done, what is missing, open decisions (2026-11-23) |
| -  | [Comparison_Algorithms](Comparison_Algorithms.md) | Diogo's research on the palm vein algorithm families       |

## Layout

```bash
Palm_Vein/
|-- README.md             this file
|-- pyproject.toml        Python 3.11 environment and dependencies (no deep learning)
|-- docs/                 requirements, algorithms, how to run
|-- configs/              datasets.yaml, algorithms.yaml, protocol.yaml, experiments.yaml, recognizer.yaml
|-- src/palm_vault/
|   |-- datasets/         readers of the 3 datasets (MMU, PolyU NIR, CASIA 940) -> manifests
|   |-- algorithms/       adapter interface + bob_vein.py (MC, WLD + Miura), lbp.py and compcode.py (ours, from Kong & Zhang 2004)
|   |-- protocol/         dev/test split, genuine and impostor pairs
|   |-- scoring/          parallel extraction and comparison -> score files
|   |-- evaluation/       metrics (EER, FNMR at FMR, d', bootstrap CIs), plots, choice
|   `-- recognizer.py     PalmRecognizer(zone="suite"|"vault"): the chosen algorithm, ready to use
|-- scripts/              one script per phase (fetch, download, manifest, pairs, run, evaluate, set, retry)
|-- protocols/            pairs.sha256: hash of every pair list
|-- third_party/          git-ignored: bob.bio.vein algorithm files
|-- data/                 git-ignored: the dataset
|-- cache/                git-ignored: templates
`-- results/              git-ignored: manifests, pairs, scores, evaluation
```

## Setup and run

```bash
# from work/Algorithms/Palm_Vein/  (uv: see work/Algorithms/Iris/README.md)
uv venv --python 3.11 .venv
source .venv/bin/activate
uv pip install -e .

python scripts/fetch_algorithms.py       # bob.bio.vein algorithm files (pinned wheel) -> third_party/
python scripts/download_datasets.py      # Phase 1: MMU, PolyU NIR, CASIA 940 -> data/ (1.3 GB, no login)
python scripts/build_manifest.py         # Phase 2: palm ROIs, checks, deduplication
python scripts/make_pairs.py             # Phase 3: dev/test split by person + pairs
python scripts/run_experiments.py        # Phase 4: templates + scores for the 4 algorithms
python scripts/evaluate.py               # Phases 5-6: tables, DET, choice -> results/evaluation/
python scripts/set_recognizer.py         # Phase 7: chosen algorithm + 2 thresholds -> configs/recognizer.yaml
python scripts/retry_analysis.py         # suite and vault FRR with 0, 1, 2 retries
```

## Using the chosen algorithm

```python
from palm_vault import PalmRecognizer

suite = PalmRecognizer(zone="suite")            # threshold for FMR 8.3e-6 (palm vein alone)
vault = PalmRecognizer(zone="vault")            # threshold for FMR 1e-4 (third factor)
t1 = suite.enroll("ceo_left_1.bmp", hand="left")
suite.identify("probe.bmp", {"ceo": t1, "cfo": t2}, hand="left")   # best match or None (1:N)
```

Until Phase 7 the config is provisional: `compare` works, `verify`/`identify` refuse to decide.

## Data policy

No image goes into git. MMU is CC BY-NC 4.0; the PolyU and CASIA copies are for research only (original databases need an academic agreement). Cite all three in the reports.
