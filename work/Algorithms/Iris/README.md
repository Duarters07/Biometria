# Iris Recognition - Algorithms

This folder contains the iris recognition work for the High-Security Vault. The vault grants access only when the left iris, the right iris and the palm vein all match, and every error rate behind that design (FMR 3e-5 and FNMR 0.78 % per eye) is a placeholder taken from the literature. The goal here is to build our own iris comparator and measure it on public NIR databases, so that Report 2 rests on measured DET curves and we have an independent reference to audit the commercial reader's datasheet (C-05). The commercial reader stays in the architecture; this comparator does not replace it.

## Scope after the suite correction

Every requirement in [`docs/00_Requirements.md`](docs/00_Requirements.md) is derived from the vault. Report 1, `work/Markdowns/02_*` and `03_*` still describe the old iris-at-the-suite design and have not yet been updated.

## Documents

| #  | Document                                        | Content                                                              |
|----|-------------------------------------------------|----------------------------------------------------------------------|
| 00 | [Requirements](docs/00_Requirements.md)         | What the iris comparator must achieve, derived from the vault budget |
| 01 | [Dataset Audit](docs/01_Dataset_Audit.md)       | Independent check of the iris datasets in `work/datasets/README.md`  |
| 02 | [Algorithms](docs/02_Algorithms.md)             | Candidate algorithms with links, results on our datasets, choice     |
| 03 | [Score Format](docs/03_Score_Format.md)         | Common score file format for iris and palm vein (vault fusion)       |

## Layout

The base algorithm is [open-iris](https://github.com/worldcoin/open-iris). Our package is called `iris_vault` because open-iris already uses the import name `iris`.

```bash
Iris/
|-- README.md             this file
|-- pyproject.toml        Python 3.10 environment and dependencies
|-- docs/                 requirements, dataset audit, algorithms, score format
|-- configs/
|   `-- datasets.yaml     where each database lives, its layout and expected counts
|-- protocols/            versioned CSV splits and comparison lists (small files only)
|-- src/iris_vault/       python package
|   |-- datasets/         one loader per database -> common manifest
|   |-- pipeline/         wrapper around open-iris: image -> template or failure
|   |-- segmentation/     our segmentation improvements
|   |-- protection/       keyed cancelable transform
|   `-- evaluation/       DET, EER, FNMR at FMR, FTA, 1:N, L AND R fusion
|-- scripts/              build_manifest -> extract -> score -> evaluate
|-- tests/
|-- data/                 git-ignored: the databases
`-- results/              git-ignored, except figures/tables used in the reports
```

## Setup

open-iris pins `numpy==1.24.4` and `onnxruntime==1.16.3`, which only exist up to **Python 3.11**. The system Python (3.14) cannot install it, so use a separate 3.10 environment:

```bash
# once: install uv (user-level Python version manager)
curl -LsSf https://astral.sh/uv/install.sh | sh

# from work/Algorithms/Iris/
uv venv --python 3.10 .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

Then download the databases into `data/` following [`configs/datasets.yaml`](configs/datasets.yaml).

## Data policy

- **No image goes into git.** The CASIA licence forbids redistribution, and the files are large. Databases live in a local, git-ignored folder and the path is set in `configs/`.
- Download from the **official source** wherever there is one (see [`docs/01_Dataset_Audit.md`](docs/01_Dataset_Audit.md)), not from Kaggle re-uploads.
- Cite every database in the reports as its licence requires.
