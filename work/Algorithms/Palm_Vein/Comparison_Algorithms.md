# Palm Vein — Research on Comparison Algorithms

Nov 18, 2026 · @Diogo · updated Nov 23, 2026

## The problem the algorithm has to solve

> **Update 2026-11-23.** After the correction of Presentation 1, palm vein is the **only modality of the Executive Suite** and still the third factor of the Vault. The suite is now the binding case. Requirements: [`docs/00_Requirements.md`](docs/00_Requirements.md). Pipeline status and open points: [`docs/04_Status.md`](docs/04_Status.md).

Palm vein has two roles, with different targets:

| Zone | Role | N | Per-comparison FMR | FNMR limit |
| --- | --- | :-: | :-: | --- |
| **Suite** | Only modality, 1:N over the 12 board members | 12 | **8.3e-6** | **2 %** (suite FRR, FTA included) |
| Vault | Third trait, score-level fusion with both irises (Report 2: AND) | 4 | 1e-4 (Report 2); floor at 0.1 + weighted sum (Report 3) | 2.53 % (vault FRR ≤ 5 %); 0.5 % assumed in Report 1 |

- **Mode:** *open-set* identification. There is no claimed identity (no card, no PIN); the impostor is not enrolled and must be rejected.
- **Decision rule:** compare the sample against the enrolled templates, keep the best score, accept only if it passes the zone's threshold τ. At the vault the candidate must also be the one the iris identified.
- **Suite:** no second modality to lean on. FAR\_system = 12 × FMR\_palm ≤ 1e-4 gives FMR\_palm ≤ 8.3e-6, and FRR = FTA + (1 − FTA) × FNMR ≤ 2 %.
- **Vault, role in the fusion:** in Report 1 and 2, AND with both irises (9e-10): FAR\_system = 4 × 9e-10 × FMR\_palm = 3.6e-13 with FMR\_palm = 1e-4. In Report 3, score-level fusion with floors: vault FAR 4.8e-10 with 2 retries, FRR 0.91 % (`work/Measurements/fusion/fusion.md`).
- **Vault, FNMR budget:** with FTA = 1 % and FNMR\_iris(2 eyes) = 1.554 %, the vault FRR stays ≤ 5 % (A-03) only if FNMR\_palm ≤ 2.53 %. These iris figures are Report 1 placeholders; the iris evaluation (`work/Algorithms/Iris`) has since measured worse values, so this budget must be recomputed once palm vein is measured.
- **Sensor:** NIR, contactless. The hand rotates, shifts and changes distance between captures; the algorithm has to tolerate this.

Why develop a comparator if the final system uses a commercial reader: there is no independent palm vein evaluation equivalent to NIST IREX. A comparator of our own, measured on a public database, is the reference that lets us audit the vendor's figures (C-05).

## State of the art: five families

The palm vein literature splits into five families; all share the same chain (ROI → enhancement → extraction → comparison) and differ in what they extract and how they compare.

| Family | What it extracts | How it compares | Reference | Published result |
| --- | --- | --- | --- | --- |
| Vein structure | Binary vein map (Repeated Line Tracking, Maximum Curvature, Wide Line Detector) | Miura correlation, with displacement search | [Miura et al. 2004 / 2005](https://gitlab.idiap.ch/bob/bob.bio.vein/-/commit/a0aed3f5a2bbd64800f96397d77b97086374e7e2); [bob.bio.vein](https://idiap.ch/software/beat/docs/bob/bob.bio.vein/v3.0.0/baselines.html) | VERA *Finger*, Nom protocol: HTER 4.5 % (MC), 9.9 % (WLD), 23.6 % (RLT). Finger, not palm |
| Texture | LBP histograms over the circular-Gabor-enhanced image | Histogram intersection | [Tome & Marcel, BIOSIG 2015](https://publications.idiap.ch/publications/show/3224) | Official VERA PalmVein baseline, with public code |
| Orientation codes | Dominant orientation of a Gabor filter bank, as bits | Hamming / bitwise angular distance | [Kong & Zhang, ICPR 2004 (CompCode)](https://personal.ntu.edu.sg/AdamsKong/publication/ICPR_2004.pdf); [Kong, thesis](https://www3.ntu.edu.sg/home/AdamsKong/publication/PhD_thesis_Adams_Final.pdf) | Created for palmprint as a generalisation of IrisCode; applying it to veins is our adaptation |
| Keypoints | SIFT / RootSIFT / ORB descriptors | Number of valid matches after RANSAC | [Ladoux et al., ICB 2009](https://www.sciweavers.org/node/313878); [Contactless RootSIFT](https://pmc.ncbi.nlm.nih.gov/articles/PMC4035260) | Natural tolerance to rotation and translation; tested on small databases |
| Deep learning | Embedding learned by a CNN / Mamba | Cosine | [Topology-Aware Mamba, arXiv 2608.08951](https://arxiv.org/pdf/2608.08951); [Wulandari et al., Sensors 2024](https://www.mdpi.com/1424-8220/24/2/341) | VERA PalmVein: EER 0.61 %, accuracy 92.42 % (best recent value found) |

The 0.61 % EER on VERA is the current ceiling in the literature, and even that is far from "FNMR 0.5 % at FMR 1e-4": VERA is a hard database (contactless, two sessions).

## Decision matrix

Orientation codes are the only family that is strong on the two criteria specific to this project: estimating FMR below what the database can measure, and protecting the template (GDPR). Same logic as the 7-factor matrix: H = High, M = Medium, L = Low, and high is always better.

| Family | Expected accuracy (VERA) | Pose tolerance | Tail FMR estimation | Cancelable template | No training | Explainable within the course |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| **Orientation codes** | M–H | M | **H** | **H** | H | H |
| Vein structure | M | M | L | L | H | H |
| Texture (LBP) | M | M | L | M | H | H |
| Keypoints | M | **H** | L | L | H | M |
| Deep learning | **H** | **H** | L | M | **L** | L |

Why each criterion:

- **Tail FMR estimation:** VERA only measures reliably down to about 1e-5. With binary codes and Hamming distance, the impostor distribution fits a binomial ([Daugman's](https://www.cl.cam.ac.uk/~jgd1000/Searching_for_Doppelgangers_IET.pdf) model for iris), which allows a well-founded extrapolation. Correlation, histograms, keypoint counts and cosines have no such model.
- **Cancelable template:** a fixed-length binary code accepts a keyed per-zone bit permutation without losing performance; this gives revocability and non-linkability (C-03, C-04). A spatial map or a variable-size set of keypoints does not.
- **No training:** VERA has 220 hands. A network trained on that risks overfitting and forces a split between training and evaluation data, further reducing the pairs available to measure FMR.

The ratings are ours, not measured; the expected accuracy is what Report 2 will confirm.

## The choice

One main family adapted to veins, one baseline from another family to validate the evaluation, and the fusion of both only as a measured experiment.

| Role | Algorithm | Purpose |
| --- | --- | --- |
| **Main** | Gabor orientation codes + masked Hamming distance | The comparator that goes into the vault architecture |
| Baseline | Circular Gabor + LBP + histogram intersection (Tome & Marcel) | Reproducing the published value proves our evaluation protocol is correct |
| Experiment | Score-level fusion of the two (*multi-algorithm*, Ross taxonomy) | Measure whether two algorithms on the same image gain anything |
| Reference | Deep learning (EER 0.61 % on VERA) | State-of-the-art ceiling; not implemented |

Main algorithm pipeline:

1. **ROI:** hand contour and finger valleys (reusing `hand_geometry.py` from Challenge 4) → square aligned with the palm, normalised in scale and rotation.
2. **Enhancement:** CLAHE to even out the NIR illumination.
3. **Extraction:** bank of 6 Gabor filters; at each pixel the orientation with the strongest response is kept (3 bits). Mask for low-response regions.
4. **Comparison:** normalised Hamming distance over the valid bits of both masks, minimum over small displacements (like rotation in IrisCode).
5. **Decision:** best score over the 4 signatories, accepted if ≤ τ\_vault.

Status in the team pipeline (2026-11-23): `work/Algorithms/Palm_Vein` evaluates Maximum Curvature + Miura, Wide Line Detector + Miura and LBP, all existing open-source code (requirement R-PV-06). Orientation codes have no public palm vein implementation, so they were added on 2026-11-23 as our reimplementation of Kong & Zhang 2004 (`src/palm_vault/algorithms/compcode.py`), the fourth candidate, as allowed by the professor's guidance (base the work on published, tested algorithms).

Caution with the fusion experiment: two algorithms on the same image are correlated, so their FMRs **do not** multiply as they do for iris × palm vein. The gain has to be read from the DET curve.

## Evaluation plan

> The pipeline currently uses **MMU DB\_Vein** (98 persons, 1 959 NIR palm ROIs, no access request needed, dev/test split by person). VERA remains the target for comparison with published results, pending the access request.

We evaluate on VERA PalmVein with enrolment from session 1 and probes from session 2, measure down to \~1e-5 and extrapolate the tail with the binomial model.

- **Database:** [VERA PalmVein](https://www.idiap.ch/en/dataset/vera-palmvein), 2200 NIR images = 110 people × 2 hands × 5 images × 2 sessions ([description](https://arxiv.org/pdf/2401.08079)). Each hand is a class (220).
- **Pairs:** 5,500 genuine and \~1.2 million impostor pairs across sessions.
- **Resolution:** by the rule of 3, zero false matches in 1.2 M pairs gives FMR ≤ 2.5e-6 (95 %). Since images repeat across pairs, we treat \~1e-5 as the reliable limit.
- **1:1 metrics:** DET curve, EER, and the value that matters: **FNMR at FMR = 1e-4**.
- **Open-set 1:N metrics:** simulate galleries of 4 randomly drawn hands, using the rest as non-enrolled impostors; measure FPIR and FNIR and compare with FAR\_system ≈ 4 × FMR.
- **Tail:** fit a binomial to the impostor scores. The degrees of freedom come from the mean and standard deviation of the scores, as in IrisCode ([Daugman](https://www.cl.cam.ac.uk/~jgd1000/Searching_for_Doppelgangers_IET.pdf)):

```latex
m = \frac{p\,(1-p)}{\sigma^2}, \qquad \mathrm{FMR}(\tau) = \sum_{k=0}^{\lfloor \tau m \rfloor} \binom{m}{k} p^k (1-p)^{m-k}
```

- **PAD:** run the same comparator on [VERA Spoofing PalmVein](https://www.idiap.ch/en/dataset/vera-spoofing-palmvein) and measure the SFAR (rate of accepted printed attacks).
- **Tools:** DET/ROC scripts from Challenge 5 (`ScoreAnaysis.m`, `DET_ROC_demo.m`).

## Risks and questions for the professor

The biggest risk was that the provisional FNMR of 0.5 % is optimistic (measured: 0.24 % on PolyU NIR, but 17.2 % on our RD920 with one volunteer); the second is that palm vein is easier to spoof than our diagram assumes.

- **Suite target:** FNMR ≤ 2 % at FMR 8.3e-6 with palm vein alone is more demanding than any published VERA result (best EER 0.61 %). It may need retries or a better capture; `scripts/retry_analysis.py` measures both zones with 0, 1 and 2 retries.
- **Optimistic FNMR:** the best published result on VERA is an EER of 0.61 %, so the FNMR at FMR = 1e-4 will be higher. There is margin up to 2.53 %, but it has to be measured. Mitigating factor: the commercial reader produces better images than VERA.
- **PAD:** printed vein images re-presented to the sensor reached an [SFAR of 65 %](https://infoscience.epfl.ch/record/206815/files/Tome_ICB2015-SpoofingPalmvein.pdf?version=1). The phrase "liveness largely intrinsic" in the architecture diagram must be corrected.
- **Contactless pose:** if ROI alignment fails, FNMR rises; the displacement search only covers small errors.
- **Access to VERA:** distribution is handled by Idiap and likely requires a request with an academic licence; request it now.

To bring to class:

- [ ] Do you accept that we develop our own comparator as a reference to audit the commercial reader, keeping the COTS device in the architecture?
- [ ] Is there an NIR sensor or camera in the lab for the physical tests Report 2 requires?
- [ ] Is the binomial tail extrapolation accepted as evidence for FMR below 1e-5, or do you want measured values only?

## References

1. Tome, P. & Marcel, S. (2015). [Palm Vein Database and Experimental Framework for Reproducible Research](https://publications.idiap.ch/publications/show/3224). BIOSIG 2015.
2. Tome, P. & Marcel, S. (2015). [On the Vulnerability of Palm Vein Recognition to Spoofing Attacks](https://infoscience.epfl.ch/record/206815/files/Tome_ICB2015-SpoofingPalmvein.pdf?version=1). ICB 2015.
3. Kong, A. W.-K. & Zhang, D. (2004). [Competitive Coding Scheme for Palmprint Verification](https://personal.ntu.edu.sg/AdamsKong/publication/ICPR_2004.pdf). ICPR 2004.
4. Kong, A. W.-K. [Palmprint Identification Based on Generalization of IrisCode](https://www3.ntu.edu.sg/home/AdamsKong/publication/PhD_thesis_Adams_Final.pdf). PhD thesis, University of Waterloo.
5. Miura, N., Nagasaka, A. & Miyatake, T. (2004, 2005). Repeated Line Tracking and Maximum Curvature; implementation and baselines in [bob.bio.vein](https://idiap.ch/software/beat/docs/bob/bob.bio.vein/v3.0.0/baselines.html).
6. Ladoux, P.-O., Rosenberger, C. & Dorizzi, B. (2009). [Palm Vein Verification System Based on SIFT Matching](https://www.sciweavers.org/node/313878). ICB 2009.
7. [Contact-free palm-vein recognition based on RootSIFT](https://pmc.ncbi.nlm.nih.gov/articles/PMC4035260). Sensors (PMC).
8. Wulandari, M. et al. (2024). [Convolutional-Neural-Network-Based Palm Vein Recognition](https://www.mdpi.com/1424-8220/24/2/341). Sensors 24(2).
9. [Topology-Aware Global-Local Mamba Networks for Palm Vein Biometrics](https://arxiv.org/pdf/2608.08951). arXiv 2608.08951.
10. [Adversarial Masking Contrastive Learning for Vein Recognition](https://arxiv.org/pdf/2401.08079). arXiv 2401.08079 (description of the CASIA, VERA and Tongji databases).
11. Daugman, J. [Searching for Doppelgängers: assessing the universality of the IrisCode impostors distribution](https://www.cl.cam.ac.uk/~jgd1000/Searching_for_Doppelgangers_IET.pdf). IET Biometrics.
