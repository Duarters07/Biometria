# 04 - Status and Open Points

Last review: 2026-11-23. The pipeline is complete in code (commit `b888256`) but **has not been run yet**: no scores, no thresholds, `configs/recognizer.yaml` is still `status: provisional`. On 2026-11-23 a fourth candidate was added: `compcode`, our reimplementation of Kong & Zhang 2004 (section 4.1). It is checked on synthetic images only (`scripts/smoke_compcode.py`), the MMU data is not on every machine.

## 1. Where palm vein stands in the project

| Zone  | Role                                | Target                         | Why it matters now |
|-------|-------------------------------------|--------------------------------|--------------------|
| Suite | Only modality (after Presentation 1) | FNMR <= 2 % at FMR 8.3e-6      | Binding case of the whole project; nothing published on VERA reaches it (best EER 0.61 %) |
| Vault | Third factor, AND with both irises  | FNMR at FMR 1e-4 (0.5 % assumed) | The iris evaluation already needs 2 retries to keep the vault FRR <= 5 % with palm vein at 0.5 % (`work/Algorithms/Iris/docs/01_Algorithms.md`, section 4). A worse palm FNMR tightens this further |

## 2. Done

| Part | State |
|------|-------|
| Phases 1-7 | Code for every phase: download, manifest, pairs, templates + scores, evaluation, choice, `PalmRecognizer` |
| Algorithms | `mc_miura`, `wld_miura` (bob.bio.vein files, unmodified), `lbp` (scikit-image) and `compcode` (ours, from Kong & Zhang 2004; smoke test on synthetic images passes) |
| Dataset | MMU DB_Vein palm ROIs: 98 persons, 196 hands, 1 959 images; 50/50 dev/test split by person |
| Protocol | Same pairs for every algorithm, hashed in `protocols/pairs.sha256` (~4 400 genuine and ~4.7e5 impostor pairs per split) |
| Metrics | EER, FNMR at FMR 8.3e-6 and 1e-4, d', person bootstrap CIs, DET, FTA counted and ignored |
| Docs | 00 Requirements, 01 Algorithms, 03 How to run, Diogo's literature research (`Comparison_Algorithms.md`) |

## 3. To do, in order

- [ ] Run phases 1-7 (`docs/03_How_To_Run.md`) on the machine that has MMU DB_Vein: ~1.3 GB download, ~15-30 min of scoring, now with the 4 algorithms.
- [ ] Tune the CompCode filter scale (`omega`, wavelength) on the **dev** split only (e.g. 0.3 / 0.4 / 0.5), then fix it before looking at test.
- [ ] Validate CompCode on Tongji palmprint ROIs against the published EER of 0.11 % (needs a Tongji reader + a `tongji_palmprint` entry in `configs/datasets.yaml`).
- [ ] Fill section 4 "Results" of `docs/01_Algorithms.md` from `results/evaluation/selection.md`.
- [ ] Put the measured vault palm FNMR into `PALM_FNMR` of `work/Algorithms/Iris/scripts/retry_analysis.py` and re-run it: the vault FRR is then fully measured.
- [ ] Report the FMR with **same-side impostors only** next to the current "any side" figure (see 4.2).
- [ ] Send the VERA PalmVein access request (Idiap), to compare against published results.
- [ ] Update Report 1 / `work/Markdowns/02_*`, `03_*`: they still describe the iris-only suite.

## 4. Open points found in the review

### 4.1 Orientation codes: decided, added as our reimplementation

`Comparison_Algorithms.md` recommends Gabor orientation codes + Hamming distance as the main algorithm: binary templates allow a binomial fit of the impostor tail (FMR below what the dataset can measure) and cancelable templates (bit permutation per zone). No public palm vein implementation exists. The professor's guidance is to base the work on existing, published and tested algorithms, not necessarily on existing code, so R-PV-06 was reworded and CompCode was reimplemented from the paper (`src/palm_vault/algorithms/compcode.py`, `configs/algorithms.yaml`).

- As in the paper: Lee's Gabor, 6 orientations, competitive (min) rule, 3-bit code with Hamming = angular distance, 128 -> 32 x 32 code, translation search.
- Ours: CLAHE, filter scale for vein width (omega 0.4, to tune on dev), shift +-16 px.
- Synthetic smoke test (60 hands x 6): EER 0.11 %, d' 5.15, impostor mean 0.458; LBP on the same images EER 1.67 %. Only proves the code works.
- Caveat for the binomial tail fit: the score is a **minimum over 81 translations**, which narrows and shifts the impostor distribution below 0.5. Fit the binomial to single-alignment scores and apply the min-over-k correction (as Daugman does for IrisCode rotations), not directly to the final scores.

### 4.2 Left-vs-right impostors make FMR optimistic

`configs/protocol.yaml` uses `impostor_sides: any` to reach ~4.7e5 impostors per split. Left-vs-right pairs of different persons are easier to reject than same-side pairs, so the measured FMR at a given threshold is lower than a same-side attacker would face. Fix: report both figures (thresholds fixed on same-side), or at least state the bias in the report.

### 4.3 FMR 8.3e-6 is at the edge of what MMU can measure

At 4.7e5 impostors, FMR 8.3e-6 is about 4 false matches. The result will be "low confidence" by the rule of 3 / 30 (already flagged in `00_Requirements.md`). Options: a binomial tail fit (only meaningful for binary templates, see 4.1), or more data (VERA).

### 4.4 No published reference on MMU

Unlike the iris (open-iris checked against a paper), there is no published result of these algorithms on MMU, so the evaluation itself cannot be validated. VERA would allow it (Tome & Marcel 2015 baseline). Tongji is palmprint in visible light and SASH-VPV has 359 images, so neither replaces it.

### 4.5 LBP has no shift tolerance

The LBP adapter compares block histograms at fixed positions, so it does not meet R-PV-04. Expect it to be penalised on contactless captures; either accept this as the texture baseline or add a small displacement search.
