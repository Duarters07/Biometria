# 02 - Iris Algorithms

Candidate algorithms, with links, and how each one performs on our datasets.

## 1. Candidates

| Algorithm                  | Link                                                                                          | Approach                                              | Language         | Licence                          | Binary template |
|----------------------------|-----------------------------------------------------------------------------------------------|-------------------------------------------------------|------------------|----------------------------------|-----------------|
| **open-iris** (Worldcoin)  | [github.com/worldcoin/open-iris](https://github.com/worldcoin/open-iris)                       | Daugman: learned segmentation + Gabor code + Hamming  | Python (pip)     | MIT                              | yes             |
| **ArcIris**                | [CVRL/OpenSourceIrisRecognition](https://github.com/CVRL/OpenSourceIrisRecognition)           | Deep learning (ResNet100, ArcFace loss)               | Python, C++      | research use with citation       | no              |
| **TripletIris**            | [CVRL/OpenSourceIrisRecognition](https://github.com/CVRL/OpenSourceIrisRecognition)           | Deep learning (ConvNeXt, triplet loss)                | Python, C++      | research use with citation       | no              |
| **HDBIF**                  | [CVRL/OpenSourceIrisRecognition](https://github.com/CVRL/OpenSourceIrisRecognition)           | Human-driven binary filters + Hamming                 | Python, MATLAB   | research use with citation       | yes             |
| **OSIRIS v4.1**            | [tohki/iris-osiris](https://github.com/tohki/iris-osiris) (official source is an SVN server)  | Classical: Viterbi contours + Gabor code + Hamming    | C++ (OpenCV 2.4) | open-source (BioSecure)          | yes             |
| **USIT v3**                | [wavelab.at/sources/Rathgeb16a](https://www.wavelab.at/sources/Rathgeb16a/)                   | Classical toolkit: several segmenters and encoders    | C++              | academic use                     | yes             |
| **DGR**                    | [RenMin1991/Dyamic_Graph_Representation](https://github.com/RenMin1991/Dyamic_Graph_Representation) | Deep learning, graph representation                   | Python           | see repository                   | no              |
| **Masek**                  | [peterkovesi.com/studentprojects/libor](https://www.peterkovesi.com/studentprojects/libor/)    | Classical: Hough + 1D Log-Gabor + Hamming             | MATLAB           | free for research                | yes             |
| VeriEye (commercial)       | [neurotechnology.com/verieye](https://www.neurotechnology.com/verieye.html)                   | Closed                                                | SDK              | paid                             | -               |

## 2. Results on our datasets

Published by Khan, Flynn & Czajka (2026), [arXiv:2605.20735](https://arxiv.org/abs/2605.20735), on CASIA-Iris-Thousand and CASIA-Iris-Lamp. Images the algorithm fails to process are counted as rejections, which is what a user at the door experiences. FNMR at FMR 1e-4 (an easier point than our 3e-5).

| Algorithm   | Thousand EER | Thousand FNMR @1e-4 | Lamp EER | Lamp FNMR @1e-4 | Thousand FTE |
|-------------|--------------|---------------------|----------|-----------------|--------------|
| open-iris   | 11.31 %      | 12.10 %             | 2.88 %   | 3.35 %          | 12.18 %      |
| ArcIris     | 1.69 %       | 6.29 %              | 1.16 %   | 2.37 %          | -            |
| TripletIris | 3.07 %       | 99.43 %             | 1.13 %   | 99.44 %         | -            |
| HDBIF       | 3.51 %       | 24.67 %             | 1.60 %   | 6.49 %          | -            |
| OSIRIS v4.1 | 11.75 %      | 47.96 %             | 6.00 %   | 24.77 %         | -            |
| USIT v3     | 26.83 %      | 78.70 %             | 27.43 %  | 76.26 %         | -            |
| DGR         | 4.19 %       | 41.83 %             | 6.39 %   | 47.87 %         | -            |
| Masek       | not tested   | -                   | -        | -               | -            |
| VeriEye     | 1.87 %       | 1.88 %              | 0.41 %   | 0.41 %          | 2.35 %       |

If failed images are **ignored**, open-iris drops to 0.57 % EER and 1.14 % FNMR on Thousand (0.22 % / 0.53 % on Lamp): the best open-source matcher by far. Its problem is segmentation, not matching.

> Numbers transcribed from Tables VII and VIII of the arXiv HTML version. Confirm against the PDF before using them in a report.

**No published results** exist for these algorithms on CASIA-Iris-Interval, GMBAMU-IRIS or MMU1. Those we measure ourselves.

## 3. Against our requirements

Target: FNMR <= 1.80 % per eye at FMR 3e-5 ([00](00_Requirements.md)).

| Algorithm   | Meets FNMR target?                       | Binary template (R-IR-05) | Usable by us (R-IR-07)              | Verdict                     |
|-------------|------------------------------------------|---------------------------|-------------------------------------|-----------------------------|
| open-iris   | only if segmentation failures are fixed | yes                       | yes, Python + MIT                   | **Base**                    |
| ArcIris     | no (6.29 % at an easier point)           | no                        | yes                                 | Comparison reference        |
| HDBIF       | no                                       | yes                       | yes                                 | Discard                     |
| OSIRIS      | no                                       | yes                       | hard (OpenCV 2.4)                   | Discard                     |
| USIT        | no                                       | yes                       | hard (C++)                          | Discard                     |
| TripletIris | no                                       | no                        | yes                                 | Discard                     |
| DGR         | no                                       | no                        | yes                                 | Discard                     |
| Masek       | unknown, expected below OSIRIS           | yes                       | yes, MATLAB                         | Optional teaching baseline  |
| VeriEye     | close (1.88 % at 1e-4)                   | -                         | no, closed                          | Commercial reference only   |

**Conclusion.** No open-source algorithm meets the vault target as published. open-iris is the closest and the only one that is Python, MIT and produces a binary template. Its matcher is already good enough; what fails is segmentation (12 % FTE on Thousand). The plan is to:

1. Run open-iris as published and reproduce the numbers above, to validate our evaluation.
2. Improve its weak stage: replace or tune the segmentation and measure the FTE drop.
3. Measure the result on Thousand, Lamp and GMBAMU against the 1.80 % target.

## Open questions for the professor

- Can we build on open-iris (reuse its code) instead of writing every stage from scratch?
- Python is assumed. Is that acceptable?
