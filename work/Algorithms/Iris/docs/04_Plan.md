# 04 - Plan

Test several existing iris algorithms on the datasets chosen by Miguel, compare them with the same statistics, choose one, and leave it ready to use. The vault architecture (fusion with palm vein, 1:N search, template protection) is **not** built here.

## 1. Scope

| Item        | Decision                                                                                                   |
|-------------|------------------------------------------------------------------------------------------------------------|
| Algorithms  | open-iris, HDBIF, ArcIris (TripletIris optional). Links and reasons in [02](02_Algorithms.md)              |
| Datasets    | The four in `work/datasets/README.md`: CASIA-Iris-Thousand, CASIA-Iris-Interval, GMBAMU-IRIS, MMU1         |
| Our code    | Download, read, prepare, run, compare, statistics. The algorithms themselves are used as published         |
| Deliverable | (1) comparison of the algorithms; (2) the chosen algorithm behind a simple `IrisRecognizer` class          |

**Terms.** The lectures use FAR / FRR. Here, FMR / FNMR are the same rates measured per comparison (ISO/IEC 19795); FAR / FRR are per access decision. With one comparison per decision they are equal.

## 2. How the algorithms are managed

Every algorithm is wrapped by an **adapter** with the same interface, so the rest of the code never knows which one is running.

```
  configs/algorithms.yaml   which algorithms exist, weights, parameters
  configs/experiments.yaml  which algorithm runs on which dataset
                |
                v
  manifest --> [ adapter: open_iris | hdbif | arciris ] --> templates --> scores --> statistics
                 name, score_type (distance or similarity)
                 extract(image, eye) -> template, or failure + reason
                 compare(t1, t2)     -> score
```

- **Choosing the algorithm:** `python -m iris_vault run --algorithm open_iris --dataset casia_thousand`, or a line in `experiments.yaml`.
- **Adding an algorithm:** one adapter file in `src/iris_vault/algorithms/` and one entry in `algorithms.yaml`.
- **One algorithm per process:** HDBIF and ArcIris both ship a Python package called `modules` and cannot be imported together.
- **External code is fetched, not committed:** `scripts/fetch_algorithms.py` clones the CVRL repository at a fixed commit into `third_party/` and downloads the weights. open-iris comes from `pip`.

## 3. Folder layout (target)

```bash
Iris/
|-- configs/
|   |-- datasets.yaml        where each dataset is, layout, expected counts, download URL
|   |-- algorithms.yaml      adapters, weights, parameters
|   |-- protocol.yaml        pair rules: classes, split, impostor sampling, seed
|   |-- experiments.yaml     algorithm x dataset runs
|   |-- reference_results.yaml  published results used by the validation (Phase 5)
|   `-- recognizer.yaml      chosen algorithm + threshold (written in Phase 7)
|-- src/iris_vault/
|   |-- datasets/            one reader per dataset -> manifest
|   |-- algorithms/          base.py (interface), registry.py, one file per algorithm
|   |-- protocol/            dev/test split, genuine and impostor pairs
|   |-- scoring/             parallel comparison -> score files
|   |-- evaluation/          statistics and plots
|   `-- recognizer.py        IrisRecognizer (final deliverable)
|-- scripts/                 download_datasets, fetch_algorithms, run_all
|-- tests/                   unit tests (metrics, readers, adapters)
|-- protocols/               split files (committed, small)
|-- third_party/             git-ignored: CVRL code and weights
|-- data/                    git-ignored: datasets
|-- cache/                   git-ignored: templates
`-- results/                 git-ignored: manifests, scores, tables, figures
```

## 4. Phases

Each phase ends with a check. The next phase only starts when the check passes.

| # | Phase              | What                                                                                                   | Check (done when)                                                                                  |
|---|--------------------|--------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------|
| 0 | Environment (done) | Add PyTorch CPU and gdown; fetch CVRL code and weights; write the adapter interface and 3 adapters    | Each adapter extracts and compares the sample images shipped in the CVRL repository               |
| 1 | Download (done)    | `scripts/download_datasets.py`: GMBAMU from Zenodo, the other three from Kaggle (no login needed)     | Files in `data/`, SHA-256 in `configs/datasets.sha256`                                                                 |
| 2 | Read and prepare (done) | One reader per dataset -> `results/manifests/<dataset>.csv` (image, subject, eye)                      | Counts match `datasets.yaml`; every image has subject and eye; dropped files counted               |
| 3 | Pairs (done)       | Each eye is a class. Genuine: all pairs. Impostor: all pairs, except Thousand (fixed sample of 5e6). Thousand subjects split dev/test | Same pairs for every algorithm; no subject in both halves; counts match the formulas of Module 5 |
| 4 | Extract and score  | Every algorithm on every dataset -> templates (`cache/`) and score files (`results/scores/`, NumPy; CSV export for MATLAB in Phase 6) | Failed images kept as `fta` rows; genuine scores clearly better than impostor; impostor pairs near 0 flagged as possible hidden duplicates |
| 5 | Validation (code done) | open-iris on Thousand vs the published numbers ([02](02_Algorithms.md), section 2)                     | EER close to 0.57 % with failures ignored. If not, the error is in our code: stop and fix          |
| 6 | Compare and choose (code done) | Statistics of section 5 for every algorithm x dataset; choose with the criteria of section 6          | Comparison table and plots ready for Report 2; choice written in this file                         |
| 7 | Ready to use (code done) | `IrisRecognizer` with the chosen algorithm; threshold fixed on Thousand dev at FMR 3e-5               | `enroll`, `compare`, `verify` tested; FMR at the threshold confirmed on Thousand test             |

## 5. Statistics (same for every algorithm x dataset)

| Statistic                                                     | Why                                                         |
|---------------------------------------------------------------|-------------------------------------------------------------|
| FTA: share of images the algorithm cannot process, and why    | Acquisition quality, the main weakness found in the paper   |
| Genuine and impostor score distributions (histogram + KDE)    | As in Module 5; shows the overlap and the threshold          |
| DET curve, all algorithms on one plot                         | Which algorithm is better at every operating point          |
| EER                                                           | Single-number comparison                                    |
| FNMR at FMR 1e-3, 1e-4, 3e-5                                  | Performance at the vault operating point                    |
| All of the above with failures ignored and counted            | Separates matching quality from acquisition quality         |
| 95 % confidence intervals (bootstrap by subject)              | Whether differences between algorithms are real             |
| Decidability d' (Daugman)                                     | Separation of the two distributions in one number           |
| Confidence of each FMR target (rule of 3 / 30)                | Says when an FMR is too small for the number of impostors   |
| Extraction and comparison time                                | Whether the algorithm is usable at a door                   |

MMU1 is used for development and quick tests: it is too small to measure FMR 3e-5. Score files are stored as NumPy arrays (11.5 million rows per algorithm); Phase 6 exports CSV so they can also be read by the MATLAB scripts of the practical classes.

## 5.1 Datasets after Phase 2

Byte-identical copies are removed and subject folders sharing a file are merged (one person), otherwise copies would give genuine pairs at distance 0 and "impostor" pairs that are really genuine.

| Dataset        | Found (images / subjects) | Used (images / persons / eyes) | Genuine pairs | Image size                 | Notes                                                   |
|----------------|---------------------------|--------------------------------|---------------|----------------------------|---------------------------------------------------------|
| CASIA-Thousand | 20000 / 1000              | 19952 / 1000 / 2000            | 89 568        | 640x480                    | 48 identical copies within the same eye removed         |
| CASIA-Interval | 2639 / 249                | 2639 / 249 / 395               | 8 932         | 320x280                    | 23 eyes with a single image (impostor use only)         |
| GMBAMU         | 5501 / 312                | 4326 / 255 / 510               | 17 419        | 640x480, 480x480, 320x240  | 57 subject folders were copies of others; 47 images without eye label; 8 with conflicting labels |
| MMU1           | 450 / 45                  | 450 / 45 / 90                  | 900           | 320x240                    | Kaggle page says 46 subjects; the archive has 45        |

Copies that are not byte-identical (re-encoded) cannot be found this way. Phase 4 therefore flags impostor pairs with a near-zero score for manual inspection.

## 5.2 Pairs after Phase 3

One class = one eye of one person. Genuine: every pair of the same class. Impostor: different persons, same eye side (the two eyes of one person are never compared). Rules and seed in `configs/protocol.yaml`; the same pairs are used for every algorithm (hashes in `protocols/pairs.sha256`).

| Dataset / split      | Persons | Images | Genuine pairs | Impostor pairs                   |
|----------------------|---------|--------|---------------|----------------------------------|
| CASIA-Thousand dev   | 500     | 9 982  | 44 838        | 2 500 000 (sample of 24 860 261) |
| CASIA-Thousand test  | 500     | 9 970  | 44 730        | 2 500 000 (sample of 24 800 511) |
| CASIA-Interval       | 249     | 2 639  | 8 932         | 1 730 985 (all)                  |
| GMBAMU               | 255     | 4 326  | 17 419        | 4 660 836 (all)                  |
| MMU1                 | 45      | 450    | 900           | 49 500 (all)                     |

About 11.5 million comparisons per algorithm.

## 6. Choosing the algorithm

On Thousand test, failures counted:

1. **FNMR at FMR 3e-5 <= 1.80 %** per eye (vault limit, [00](00_Requirements.md)). Among those that pass, the lowest wins.
2. If none passes: the lowest FNMR at FMR 3e-5 wins, and the gap to 1.80 % is reported (Report 2 then revisits the vault operating point).
3. Tie-breakers: lower FTA, consistent results on Interval and GMBAMU, shorter time per access.

## 7. Final deliverable

```python
from iris_vault import IrisRecognizer

rec = IrisRecognizer()                       # algorithm and threshold from configs/recognizer.yaml
t1 = rec.enroll("eye_a.jpg", eye="left")     # template, or failure with reason
t2 = rec.enroll("eye_b.jpg", eye="left")
rec.compare(t1, t2)                          # score
rec.verify(t1, t2)                           # True / False at the chosen threshold
```

Whoever builds the vault only calls this class; changing the algorithm later is a change in `recognizer.yaml`. Also available: `identify(probe, gallery)` (1:N), `save_template` / `load_template`. `scripts/set_recognizer.py` writes `recognizer.yaml` from the evaluation; until then it is provisional and `verify` refuses to decide.

## 8. Time budget (measured on this laptop, 16 cores)

| Step                       | Measured (1 thread per process) | Plan for ~27 400 images / 11.5e6 pairs              |
|----------------------------|---------------------------------|-----------------------------------------------------|
| open-iris extraction       | 2.6 s per image                 | 15 processes: ~80 min                               |
| HDBIF extraction           | 3.6 s per image                 | 15 processes: ~110 min                              |
| ArcIris extraction         | 2.1 s per image                 | 15 processes: ~60 min                               |
| open-iris comparison       | 3.3 ms per pair                 | 14 processes: ~45 min                               |
| HDBIF / ArcIris comparison | measured on MMU1                | at most ~2 h / ~25 min                              |

Phase 4 in full takes a few hours; it runs in the background and resumes where it stopped if interrupted. Status: done for MMU1 (all three algorithms); the rest is pending. The code of Phases 5-6 is done and tested on MMU1; its results on CASIA-Thousand appear once Phase 4 has run.

## 9. Risks

| Risk                                                                                | Mitigation                                                                                          |
|-------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------|
| Official CASIA site offline (biometrics.idealtest.org does not resolve)             | Kaggle copies chosen by Miguel; research use only, cite CASIA, never commit images                  |
| Kaggle copies differ from the original                                               | Phase 2 compares counts with the official description                                               |
| Different image sizes (Interval 320x280, MMU1 320x240, GMBAMU mixed)                | Each adapter keeps its own resizing; FTA reported per dataset                                       |
| open-iris quality checks tuned for the Worldcoin camera (12 % FTE on Thousand)      | Report its default configuration; a relaxed variant only as a clearly labelled extra               |
| PyTorch and open-iris in one environment (numpy 1.24)                               | Resolution already checked; if an adapter fails in Phase 0 it gets its own environment             |
| Google Drive weights unavailable                                                    | Download once, record SHA-256; manual download as fallback                                         |
| CVRL segmentation trained partly on CASIA-Iris-Interval                             | HDBIF / ArcIris results on Interval marked as biased                                               |
| Our protocol differs from the paper's                                               | Phase 5 compares within a tolerance and documents differences                                      |
| Long runs interrupted                                                                | Every phase writes to disk; a rerun skips work already done                                         |

## 10. Out of scope

Vault architecture (two-eye fusion, 1:N search, palm vein fusion), template protection, presentation attack detection, demographic analysis, and modifying or training algorithms.
