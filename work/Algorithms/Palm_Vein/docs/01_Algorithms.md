# 01 - Palm Vein Algorithms and Dataset

## 1. Candidates

| Algorithm / family                        | Code                                                                                              | What it does                                              | Can we run it?                                                   |
|-------------------------------------------|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------|------------------------------------------------------------------|
| **Maximum Curvature + Miura match**       | [bob.bio.vein](https://pypi.org/project/bob.bio.vein/) (Idiap, GPLv3)                              | Vein centre lines from curvature, binary map, correlation | **Yes.** Algorithm files are plain numpy/scipy                    |
| **Wide Line Detector + Miura match**      | [bob.bio.vein](https://pypi.org/project/bob.bio.vein/)                                             | Binary map from a circular neighbourhood test             | **Yes.** Same package                                             |
| Repeated Line Tracking + Miura match      | [bob.bio.vein](https://pypi.org/project/bob.bio.vein/)                                             | Random line tracking                                      | Yes, but random and the weakest published (HTER 23.6 % on VERA finger) |
| **LBP histograms** (texture)              | [scikit-image](https://scikit-image.org/docs/stable/api/skimage.feature.html#skimage.feature.local_binary_pattern) | Uniform LBP block histograms, histogram intersection      | **Yes.** Family of the VERA PalmVein baseline (Tome & Marcel 2015); our settings |
| **Orientation codes (CompCode)**          | [Kong & Zhang, ICPR 2004](https://personal.ntu.edu.sg/AdamsKong/publication/ICPR_2004.pdf); our reimplementation (`compcode.py`) | Gabor orientation bits, angular (Hamming) distance        | **Yes.** No public palm vein code, so reimplemented from the paper (R-PV-06); published EER 0.11 % on Tongji palmprint for validation |
| bob.palmvein                              | [github.com/nermakov777/bob.palmvein](https://github.com/nermakov777/bob.palmvein)                  | LBP on VERA                                               | No: old bob 2 / buildout                                          |
| Deep learning (CNN, Mamba)                | [vein-biometrics](https://github.com/ridvansalihkuzu/vein-biometrics), papers                      | Learned embeddings                                        | No: no public palm vein weights or licence found                  |
| Palm-veins-identifier                     | [github.com/mfindra/Palm-veins-identifier](https://github.com/mfindra/Palm-veins-identifier)        | Gabor + SSIM                                              | No licence; author's own accuracy 55-64 %                         |

## 2. Selected (4)

| Key         | Algorithm                                | Family          | Why                                                           |
|-------------|------------------------------------------|-----------------|---------------------------------------------------------------|
| `mc_miura`  | Maximum Curvature + Miura match          | vein structure  | Best classic vein extractor in bob's published baselines (HTER 4.5 % on VERA finger) |
| `wld_miura` | Wide Line Detector + Miura match         | vein structure  | Second classic extractor, faster, different principle         |
| `lbp`       | LBP block histograms + intersection      | texture         | A different family, the one of the VERA PalmVein baseline     |
| `compcode`  | Competitive Code (Gabor orientation codes) + angular distance | orientation codes | Main candidate of the literature research (`Comparison_Algorithms.md`): binary template allows a binomial tail fit and a cancelable template |

How they are used:

- The bob files are taken from the pinned PyPI wheel (`scripts/fetch_algorithms.py`, SHA-256 checked) and run unmodified; only their bob base class is replaced by an empty stand-in, so the bob framework is not needed.
- Input: the dataset's palm ROI resized to 128 x 128. The Miura search displacement is 20 px (bob's 80/90 px defaults are for 300+ px finger images); WLD runs without bob's finger downscaling. These are the only changes of parameters, documented in `configs/algorithms.yaml`.
- `compcode` is the only algorithm written by us. It follows the paper (Lee's Gabor, 6 orientations, competitive min rule, 3-bit code with Hamming = angular distance, 128 -> 32 x 32, translation search); the filter scale and CLAHE are our adaptation to veins (`configs/algorithms.yaml`). It is checked on synthetic images by `scripts/smoke_compcode.py`; the real check is to reproduce the published CompCode EER (0.11 %) on Tongji palmprint ROIs ([Zhang et al. 2017](https://cslinzhang.github.io/ContactlessPalm/); value as tabulated in [arXiv 2504.11306](https://arxiv.org/pdf/2504.11306)).
- There is no published result of these algorithms on MMU, so the evaluation on MMU itself cannot be validated against a paper (unlike the iris).

## 3. Datasets

Three public datasets, all downloaded without an access request:

| Key           | Dataset                                         | Palms | Images used | Sessions | Capture                  | Role                                   |
|---------------|-------------------------------------------------|-------|-------------|----------|--------------------------|----------------------------------------|
| `polyu_nir`   | PolyU Multispectral Palmprint, NIR band (ROI)   | 500   | 6 000       | 2        | contact (pegs), 128 px   | **main**: choice, 4.5e6 impostors/split |
| `mmu_palm`    | MMU Contactless Palm Vein (`DB_Vein`, ROI)      | 196   | 1 959       | 1 (?)    | contactless              | consistency, contactless               |
| `casia_ms940` | CASIA Multi-Spectral Palmprint, 940 nm (ROI)    | 100   | 561         | 2        | contactless, veins only  | consistency, pure vein (small)         |

PolyU and CASIA 940 come from one Kaggle archive ([htnphong/palm-vein-data](https://www.kaggle.com/datasets/htnphong/palm-vein-data)), copies of databases whose originals require an academic agreement: research use only, no redistribution, cite PolyU and CASIA. PolyU's NIR band shows veins and palm lines, and its device uses pegs, so it is easier on pose than a contactless reader; MMU and CASIA 940 cover the contactless case. CASIA 940: 39 byte-identical copies removed (some across sessions). On PolyU and CASIA 940 only cross-session pairs are genuine.

### MMU details

[MMU Contactless Knuckle-Palm Print and Vein](https://www.kaggle.com/datasets/michaelgoh/contactless-knuckle-palm-print-and-vein-dataset) (CC BY-NC 4.0), folder `DB_Vein`, palm ROI images (`P_V*`), already cropped by the dataset:

| Item                 | Value                                                                 |
|----------------------|-----------------------------------------------------------------------|
| Persons / hands      | 98 / 196                                                              |
| Images used          | 1 959 (10 per hand, 1 identical copy removed)                         |
| Size                 | about 100 x 100 to 170 x 170 px, NIR, contactless                      |
| Dropped              | 20 unknown files (`001_VL01.b.bmp`), 20 copies in `004/archive/`      |
| Pairs per split      | ~4 400 genuine, ~4.7e5 impostor (dev and test, 49 persons each)       |

Not used: Tongji (palmprint in visible light, not veins), SASH-VPV (359-image sample), VERA PalmVein and HUTECH-CNPV1549 (access request), IEEE DataPort contactless palm vein (subscription).

## 4. Results

Run on 2026-11-23 (commit `4839085`). **CompCode is chosen** (`configs/recognizer.yaml`, `status: calibrated`, thresholds fixed on PolyU NIR dev). Values below are PolyU NIR **test**, cross-session genuine pairs, failures counted (no algorithm had an acquisition failure); source: Report 2, table `tab:palm` (`results/evaluation/` is git-ignored).

| Algorithm   | EER    | FNMR suite (FMR 8.3e-6) | FNMR vault (FMR 1e-4) | EER MMU / CASIA 940 | Time / image |
|-------------|--------|-------------------------|-----------------------|---------------------|--------------|
| **compcode**| 0.09 % | **0.62 %**              | **0.24 %**            | 0.02 / 5.03 %       | 0.03 s       |
| mc_miura    | 0.95 % | 12.21 %                 | 5.86 %                | 0.06 / 5.53 %       | 0.59 s       |
| wld_miura   | 2.16 % | 9.20 %                  | 6.71 %                | 8.25 / 14.59 %      | 0.19 s       |
| lbp         | 8.13 % | 90.32 %                 | 80.33 %               | 0.77 / 9.60 %       | 0.01 s       |
| Target      |        | <= 2 %                  | <= 0.5 % (assumed)    |                     | < 2 s        |

- CompCode, PolyU test: d' 6.16; test FMR 3e-6 at the suite threshold and 1.1e-4 at the vault threshold; 95 % bootstrap interval of the suite FNMR 0.07-1.15 %; suite FRR 0.29 % with one retry, 0.23 % with two.
- The measured vault palm FNMR (0.24 %) is now `PALM_FNMR` in `work/Algorithms/Iris/scripts/retry_analysis.py`: vault FRR 13.10 % / 6.28 % / 4.07 % with 0 / 1 / 2 retries (AND rule, Report 2). With score-level fusion (Report 3): 6.35 % / 2.10 % / 0.91 % (`work/Measurements/fusion/fusion.md`).

### How far these results go (review of 2026-11-25)

- **PolyU NIR is a palmprint database.** Its NIR band shows palm lines as well as veins, the device is contact with pegs, and CompCode was designed for palmprint. The suite result therefore shows that CompCode works on *this kind of image*, not that palm veins alone reach the target.
- **On the only pure-vein, contactless, two-session set (CASIA 940) every method degrades**: CompCode EER 5.03 %, which implies a suite FNMR far above 2 %. The drop mixes two causes, contactless capture and veins without palm lines, which this data cannot separate.
- **MMU is optimistic**: its genuine pairs are from one session, so its low EERs (CompCode 0.02 %) do not show that contactless capture is safe.
- The palm evaluation is **not validated against a published result** yet (unlike the iris with open-iris): reproducing the published CompCode EER (0.11 %) on Tongji palmprint is still to do.

