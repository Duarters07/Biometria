# 01 - Iris Algorithms

We use **existing** iris recognition algorithms, run them on our datasets and compare them. This document lists the main candidates, their links, and which ones we can actually run.

## 1. Candidates

| Algorithm       | Link                                                                                                           | Approach                                                   | Template           | Runnable by us?                                                       |
|-----------------|----------------------------------------------------------------------------------------------------------------|------------------------------------------------------------|--------------------|-----------------------------------------------------------------------|
| **open-iris**   | [github.com/worldcoin/open-iris](https://github.com/worldcoin/open-iris)                                       | Daugman: learned segmentation + Gabor phase + Hamming      | binary, 16 384 bits| **Yes.** `pip install open-iris`, MIT, Python, CPU                    |
| **HDBIF**       | [CVRL/OpenSourceIrisRecognition/HDBIF](https://github.com/CVRL/OpenSourceIrisRecognition/tree/main/methods/HDBIF) | Human-driven BSIF filters + Hamming                        | binary             | **Yes.** Python + PyTorch CPU, weights on public Google Drive         |
| **ArcIris**     | [CVRL/OpenSourceIrisRecognition/ArcIris](https://github.com/CVRL/OpenSourceIrisRecognition/tree/main/methods/ArcIris) | Deep learning (ResNet100, ArcFace loss) + cosine           | real-valued vector | **Yes.** Python + PyTorch CPU, weights on public Google Drive         |
| TripletIris     | [CVRL/OpenSourceIrisRecognition/TripletIris](https://github.com/CVRL/OpenSourceIrisRecognition/tree/main/methods/TripletIris) | Deep learning (ConvNeXt, triplet loss)                     | real-valued vector | Yes, same setup as ArcIris (optional, weak published results)         |
| OSIRIS v4.1     | [tohki/iris-osiris](https://github.com/tohki/iris-osiris) (Docker)                                             | Classical: Viterbi contours + Gabor + Hamming              | binary             | No. The Docker build downloads from an SVN server that is offline     |
| USIT v3         | [wavelab.at/sources/Rathgeb16a](https://www.wavelab.at/sources/Rathgeb16a/)                                    | Classical toolkit (WAHET, CAHT, Log-Gabor, ...)            | binary             | No. Code only on request, needs OpenCV 2.4.9 + Boost 1.59             |
| DGR             | [RenMin1991/Dyamic-Graph-Representation](https://github.com/RenMin1991/Dyamic-Graph-Representation)            | Deep learning, graph representation                        | real-valued        | No. Python 3.7 + PyTorch 1.1, needs images already segmented          |
| Masek           | [peterkovesi.com/studentprojects/libor](https://www.peterkovesi.com/studentprojects/libor/)                    | Classical: Hough + 1D Log-Gabor + Hamming                  | binary             | No. MATLAB only                                                       |
| VeriEye         | [neurotechnology.com/verieye](https://www.neurotechnology.com/verieye.html)                                    | Commercial, closed                                         | -                  | No. Paid SDK, used only as published reference                        |

Licences: open-iris is MIT. The CVRL repository allows research use with citation (no licence file).

## 2. Published results on CASIA-Iris-Thousand

From Khan, Flynn & Czajka (2026), [arXiv:2605.20735](https://arxiv.org/abs/2605.20735), Tables VII and VIII. Failures counted as rejections. To confirm against the PDF before using in a report.

| Algorithm   | EER     | FNMR @ FMR 1e-4 | EER if failures ignored | FNMR @1e-4 if failures ignored |
|-------------|---------|-----------------|-------------------------|--------------------------------|
| open-iris   | 11.31 % | 12.10 %         | 0.57 %                  | 1.14 %                         |
| ArcIris     | 1.69 %  | 6.29 %          | 1.32 %                  | 5.82 %                         |
| HDBIF       | 3.51 %  | 24.67 %         | 3.26 %                  | 24.43 %                        |
| TripletIris | 3.07 %  | 99.43 %         | 2.82 %                  | 24.85 %                        |
| OSIRIS v4.1 | 11.75 % | 47.96 %         | 11.75 %                 | 47.96 %                        |
| USIT v3     | 26.83 % | 78.70 %         | 26.83 %                 | 78.70 %                        |
| DGR         | 4.19 %  | 41.83 %         | 4.19 %                  | 41.83 %                        |
| VeriEye     | 1.87 %  | 1.88 %          | 0.00 %                  | 0.00 %                         |

No published results exist for these algorithms on CASIA-Iris-Interval, GMBAMU-IRIS or MMU1.

## 3. Selected for our evaluation

| Algorithm   | Why                                                                                                   |
|-------------|-------------------------------------------------------------------------------------------------------|
| open-iris   | Best open-source matcher when it segments; closest to how commercial readers work (Daugman IrisCode)  |
| HDBIF       | A second binary-code method with a different filter design and a different segmentation network       |
| ArcIris     | Best open-source result when failures are counted; represents the deep learning family                |
| TripletIris | Optional, only if time allows (same setup as ArcIris)                                                 |

Three families (classical Gabor, binary BSIF, deep embedding) on the same data give a fair comparison. How they are run and compared is in [03_How_To_Run](03_How_To_Run.md).

## 4. Results on our datasets

CASIA-Thousand test split, failures counted, threshold fixed on dev at FMR 3e-5 (`results/evaluation/selection.md`):

| Algorithm   | FNMR (test) | FMR (test) | Meets 1.80 % | FTA images | Time per image |
|-------------|-------------|------------|--------------|------------|----------------|
| **ArcIris** | **7.44 %**  | 3.7e-5     | no           | 0 %        | 0.10 s         |
| open-iris   | 14.23 %     | 3.8e-5     | no           | 7.66 %     | -              |
| HDBIF       | 54.89 %     | 1.4e-3     | no           | 0.02 %     | -              |

**Chosen: ArcIris** (lowest FNMR, rule 2 of [00_Requirements](00_Requirements.md)), 5.6 pp above the 1.80 % limit. Time: one image (segmentation + encoding) on an i7-11850H laptop with 8 threads; a vault attempt (2 eyes + 4 comparisons each) takes about 0.2 s, so R-IR-05 (under 1 s) is met.

Validation against the paper (`results/evaluation/validation.md`): open-iris and ArcIris reproduce all 6 published values (e.g. open-iris EER 0.57 % vs 0.57 %, ArcIris FNMR@1e-4 6.09 % vs 6.29 %). Verdict PASS.

R-IR-06 (not trained on the test images): the ArcIris encoder was trained on ten Notre Dame datasets (286 649 images, 2 759 identities); CASIA-Thousand is used only as a benchmark (Khan, Flynn & Czajka 2026, Sections III-B and III-C). Its segmentation network was trained on CASIA-Interval, so ArcIris results on CASIA-Interval are optimistic.

**HDBIF does not reproduce the paper** at low FMR (FNMR@1e-3 77 % vs 10.8 %), although its EER matches (3.27 % vs 3.26 %). A few images give degenerate templates that match almost everyone (e.g. one image appears in 478 suspicious impostor pairs, 207 impostor pairs have distance 0). Since the paper does not show this, it is most likely a difference in our setup (weights or preprocessing), not only the method. It does not change the choice.

Other datasets (failures counted, FNMR at FMR 3e-5, threshold on the same data):

| Dataset        | ArcIris | HDBIF  | open-iris | Note                                                    |
|----------------|---------|--------|-----------|---------------------------------------------------------|
| CASIA-Interval | 0.92 %  | 2.25 % | 1.60 %    | ArcIris segmentation trained on it (optimistic)         |
| GMBAMU         | 1.09 %  | 1.20 % | 17.30 %   | after merging 2 re-encoded duplicate persons (below)    |
| MMU1           | 3.1 %   | 3.1 %  | 1.2 %     | too small to measure FMR 3e-5                           |

GMBAMU: before the fix, all three algorithms fell to about 20 % FNMR at FMR 3e-5; after it, ArcIris and HDBIF meet 1.80 % and no suspicious impostor pair is left (open-iris stays high because it fails on 13 % of the images). The lowest impostor scores all came from two pairs of folders, `M (39)` / `M (55)` and `M (32)` / `M (54)` (Age 21-30, Male): the same persons saved twice with re-encoded images, which the byte hash cannot detect. They are now merged through `same_person` in `configs/datasets.yaml` (255 -> 253 persons).

Vault FRR with retries, measured on CASIA-Thousand with both eyes from the same capture (`python scripts/retry_analysis.py`, `results/evaluation/retry.md`), palm vein at its measured FNMR of 0.24 % (CompCode, PolyU NIR test, FMR 1e-4):

| Per-eye FMR | Vault FAR (design, no / 1 / 2 retries) | Vault FRR, no retry | 1 retry | 2 retries |
|-------------|----------------------------------------|---------------------|---------|-----------|
| 3e-5        | 3.6e-13 / 7.2e-13 / 1.1e-12            | 13.10 %             | 6.28 %  | 4.07 %    |
| 5e-5        | 1.0e-12 / 2.0e-12 / 3.0e-12            | 12.13 %             | 5.76 %  | 3.73 %    |
| 1e-4        | 4.0e-12 / 8.0e-12 / 1.2e-11            | 10.71 %             | 4.95 %  | 3.16 %    |

With the FMR measured on the test sets (3.7e-5 per eye, 1.1e-4 palm) the chosen point gives a vault FAR of 6e-13, or 1.8e-12 with 2 retries. This is the value used in Report 2.

Each retry adds one impostor chance (vault FAR x2, x3), still far below 1e-9. Failures concentrate on some eyes, so a retry helps much less than the "independent attempts" estimate. With ArcIris, the vault meets FRR <= 5 % only with **2 retries** (3 attempts).

> **Report 3 update.** The table above is the AND rule of Report 2, whose FAR multiplies the two eyes as if they were independent. They are not (impostor joint tail 5.2 × the product). The vault now uses score-level fusion with floors (`scripts/fuse_vault.py`): FAR **4.8e-10** for 4 signatories and 3 attempts, FRR **6.35 % / 2.10 % / 0.91 %** after 1 / 2 / 3 attempts. The vault keeps **2 retries**. Details in `work/Measurements/fusion/fusion.md`.
