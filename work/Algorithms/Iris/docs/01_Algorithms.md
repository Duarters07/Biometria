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
