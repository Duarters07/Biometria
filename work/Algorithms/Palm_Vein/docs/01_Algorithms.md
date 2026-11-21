# 01 - Palm Vein Algorithms and Dataset

## 1. Candidates

| Algorithm / family                        | Code                                                                                              | What it does                                              | Can we run it?                                                   |
|-------------------------------------------|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------|------------------------------------------------------------------|
| **Maximum Curvature + Miura match**       | [bob.bio.vein](https://pypi.org/project/bob.bio.vein/) (Idiap, GPLv3)                              | Vein centre lines from curvature, binary map, correlation | **Yes.** Algorithm files are plain numpy/scipy                    |
| **Wide Line Detector + Miura match**      | [bob.bio.vein](https://pypi.org/project/bob.bio.vein/)                                             | Binary map from a circular neighbourhood test             | **Yes.** Same package                                             |
| Repeated Line Tracking + Miura match      | [bob.bio.vein](https://pypi.org/project/bob.bio.vein/)                                             | Random line tracking                                      | Yes, but random and the weakest published (HTER 23.6 % on VERA finger) |
| **LBP histograms** (texture)              | [scikit-image](https://scikit-image.org/docs/stable/api/skimage.feature.html#skimage.feature.local_binary_pattern) | Uniform LBP block histograms, histogram intersection      | **Yes.** Family of the VERA PalmVein baseline (Tome & Marcel 2015); our settings |
| Orientation codes (CompCode)              | none found for palm vein                                                                          | Gabor orientation bits, Hamming distance                  | No existing implementation (would be our own)                    |
| bob.palmvein                              | [github.com/nermakov777/bob.palmvein](https://github.com/nermakov777/bob.palmvein)                  | LBP on VERA                                               | No: old bob 2 / buildout                                          |
| Deep learning (CNN, Mamba)                | [vein-biometrics](https://github.com/ridvansalihkuzu/vein-biometrics), papers                      | Learned embeddings                                        | No: no public palm vein weights or licence found                  |
| Palm-veins-identifier                     | [github.com/mfindra/Palm-veins-identifier](https://github.com/mfindra/Palm-veins-identifier)        | Gabor + SSIM                                              | No licence; author's own accuracy 55-64 %                         |

## 2. Selected

| Key         | Algorithm                                | Family          | Why                                                           |
|-------------|------------------------------------------|-----------------|---------------------------------------------------------------|
| `mc_miura`  | Maximum Curvature + Miura match          | vein structure  | Best classic vein extractor in bob's published baselines (HTER 4.5 % on VERA finger) |
| `wld_miura` | Wide Line Detector + Miura match         | vein structure  | Second classic extractor, faster, different principle         |
| `lbp`       | LBP block histograms + intersection      | texture         | A different family, the one of the VERA PalmVein baseline     |

How they are used:

- The bob files are taken from the pinned PyPI wheel (`scripts/fetch_algorithms.py`, SHA-256 checked) and run unmodified; only their bob base class is replaced by an empty stand-in, so the bob framework is not needed.
- Input: the dataset's palm ROI resized to 128 x 128. The Miura search displacement is 20 px (bob's 80/90 px defaults are for 300+ px finger images); WLD runs without bob's finger downscaling. These are the only changes of parameters, documented in `configs/algorithms.yaml`.
- There is no published result of these algorithms on MMU, so unlike the iris there is no validation against a paper.

## 3. Dataset

[MMU Contactless Knuckle-Palm Print and Vein](https://www.kaggle.com/datasets/michaelgoh/contactless-knuckle-palm-print-and-vein-dataset) (CC BY-NC 4.0), folder `DB_Vein`, palm ROI images (`P_V*`), already cropped by the dataset:

| Item                 | Value                                                                 |
|----------------------|-----------------------------------------------------------------------|
| Persons / hands      | 98 / 196                                                              |
| Images used          | 1 959 (10 per hand, 1 identical copy removed)                         |
| Size                 | about 100 x 100 to 170 x 170 px, NIR, contactless                      |
| Dropped              | 20 unknown files (`001_VL01.b.bmp`), 20 copies in `004/archive/`      |
| Pairs per split      | ~4 400 genuine, ~4.7e5 impostor (dev and test, 49 persons each)       |

The other datasets of `work/datasets/README.md` are not used: Tongji is palmprint (visible light, not veins), SASH-VPV is a 359-image sample, VERA needs an access request.

## 4. Results

To be filled after Phase 4-6 (`results/evaluation/selection.md`).
