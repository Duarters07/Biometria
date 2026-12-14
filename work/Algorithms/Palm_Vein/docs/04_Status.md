# 04 - Status and Open Points

Last review: 2026-12-03 (after Report 2). Final delivery (Report 3 and presentation): 2026-12-17.

**Where we are:** the pipeline has run on three datasets and **CompCode is chosen and calibrated** (`configs/recognizer.yaml`). On PolyU NIR test it meets both palm targets (suite FNMR 0.62 % at FMR 8.3e-6, vault 0.24 % at FMR 1e-4). The open question is how far that result transfers to pure palm veins captured contactless, where every method degrades (CompCode EER 5.03 % on CASIA 940). On our own RD920 images (one volunteer, `work/Measurements/palm_rd920/compcode_rd920.md`) other palms stay apart as on PolyU, but 42.9 % of genuine pairs are rejected at the suite threshold when the hand pose changes (18.8 % with a +-15 degree rotation search, threshold not recalibrated). Results and their limits: [`01_Algorithms.md`, section 4](01_Algorithms.md#4-results).

## 1. Where palm vein stands in the project

| Zone  | Role                                 | Target                     | Measured (PolyU NIR test, CompCode)        | Status |
|-------|--------------------------------------|----------------------------|--------------------------------------------|--------|
| Suite | Only modality (after Presentation 1) | FNMR <= 2 % at FMR 8.3e-6  | 0.62 % (CI 0.07-1.15 %); max. 1 retry (with 2 the suite FAR is 3 × 3.6e-5 = 1.08e-4 > 1e-4) | met on PolyU; **not met on pure-vein contactless data** (CASIA 940 EER 5.03 %, RD920 1 volunteer: 17.2 % with finger-valley ROI, 11.3 % with rotation search) |
| Vault | Third trait, score-level fusion with both irises | floor at FMR 0.1, weight 0.5 (Report 2: FNMR at FMR 1e-4) | 0.24 % at FMR 1e-4 | met; vault FAR 4.8e-10, FRR 6.35 % in one try, 0.91 % with 2 retries (`work/Measurements/fusion/fusion.md`) |

## 2. Done

| Part | State |
|------|-------|
| Pipeline | Phases 1-7 run on 2026-11-23; `PalmRecognizer` calibrated (suite 0.3726, vault 0.3911, CompCode distance) |
| Algorithms | `compcode` (ours, Kong & Zhang 2004), `mc_miura`, `wld_miura` (bob.bio.vein), `lbp` (scikit-image) |
| Datasets | PolyU NIR (main: 500 palms, 2 sessions, 4.5e6 impostors in test), CASIA 940 (pure vein, contactless, 2 sessions, 561 images), MMU (contactless, 1 session) |
| Protocol | Cross-session genuine pairs on PolyU and CASIA 940; thresholds on dev, results on test; pair hashes in `protocols/pairs.sha256` |
| Iris link | `PALM_FNMR = 0.0024` in `work/Algorithms/Iris/scripts/retry_analysis.py` |
| RD920 | Ubuntu driver and capture (`work/Acquisition/rd920_capture.py`), ROI extraction (`src/palm_vault/roi_rd920.py`), CompCode on RD920 frames (`scripts/rd920_eval.py`) |
| Report 2 | Palm results, DET and score figures, RD920 pilot and CompCode on RD920, requirements check (`Reports/Report_02/body.tex`, sections 3 and 4) |

## 3. To do, in order

Done for Report 2 (2026-12-03):

- [x] Report 2 wording for the suite result: "met on PolyU NIR", RD920 with free pose "open".
- [x] CompCode on our own sensor (RD920 pilot, one volunteer, no hand guide).
- [x] PolyU count in Report 2: 500 palms (see 4.4).
- [x] Vault FAR consistent in Report 2: design 3.6e-13 (section 2), measured 6e-13 and 1.8e-12 with 2 retries (results and requirements check). Superseded in Report 3 by score-level fusion: 4.8e-10 with 2 retries.
- [x] `work/Markdowns/01-03`: note at the top with the design after Report 2 (palm vein suite).

For Report 3 (2026-12-17):

- [x] **ROI alignment** on RD920 frames (finger valleys, `roi_rd920.py`, 2026-12-09): suite FNMR on the pilot 42.9 % -> 17.2 % (41.9 % with the old ROI on the same 35 frames). 4 frames with closed fingers are refused.
- [x] **Rotation search with the threshold recalibrated on PolyU dev** (`scripts/calibrate_rotation.py`, `configs/rotation_search.yaml`): suite threshold 0.3726 -> 0.3703, PolyU test FMR 5.6e-6 and FNMR 0.59 %. RD920 pilot FNMR with the search 11.3 %.
- [x] **Pose hints** in `rd920_capture.py`: frame accepted only when the ROI can be cut and the tilt is under 30 degrees (pilot: 10 % FNMR between such frames), hint printed otherwise. Session in the file names.
- [ ] **Acquisition campaign**: 5-10 volunteers, 2 sessions, room light, 50 lux, wet hands; genuine and impostor pairs on RD920 between different persons.
- [ ] **Template protection** for CompCode (keyed permutation, probe shifts in memory): DET with and without, revocability, unlinkability.
- [ ] **PAD test** on RD920 (printed palm, phone screen): APCER / BPCER.
- [ ] **Tune the CompCode filter scale** (`omega`, now 0.4, untuned) on PolyU dev and CASIA 940.
- [ ] Validate CompCode on Tongji palmprint against the published EER of 0.11 % (optional).
- [ ] Report the FMR with **same-side impostors** where the hand is known (MMU, CASIA 940).
- [ ] VERA PalmVein access request (Idiap), optional.

## 4. Open points

### 4.1 PolyU NIR measures palm lines as well as veins

PolyU Multispectral is a palmprint database. Its NIR band shows the principal lines and wrinkles next to the veins, the device holds the hand with pegs, and CompCode is the reference palmprint algorithm. So the PolyU result shows that CompCode works on this kind of image, not that palm veins alone reach FMR 8.3e-6 at FNMR 2 %. A dedicated palm vein reader (850-940 nm, contactless) sees mostly veins, which is the CASIA 940 case.

### 4.2 CASIA 940: two causes mixed

On CASIA 940 (940 nm, veins only, contactless, two sessions) CompCode has EER 5.03 % and MC + Miura 5.53 %. Report 2 attributes the drop to contactless capture and answers with a hand guide. The drop can equally come from the absence of palm lines; this data cannot tell the two apart. A hand guide fixes the first cause, not the second. CASIA 940 has 1.6e5 impostor pairs, too few to measure FMR 8.3e-6, but an EER of 5 % already rules out FNMR <= 2 % at that FMR.

### 4.3 MMU is optimistic

MMU genuine pairs come from a single session, so CompCode's 0.02 % EER there is not evidence that contactless capture is safe. Use MMU as a consistency check only.

### 4.4 PolyU subjects are palms, not persons

The Kaggle copy does not say which palm belongs to which person or hand, so each of the 500 palms is a subject. Consequences: the dev/test split may put the two hands of one person on different sides, and impostor pairs may include the two hands of one person. Both effects are expected to be small (left and right vein patterns are different), Report 2 now says 500 palms.

### 4.5 Smaller points

- Impostors are "any side" on all three sets, which makes FMR slightly optimistic.
- The binomial tail fit for CompCode must use single-alignment scores plus the min-over-81-shifts correction (as Daugman does for iris rotations), not the final scores directly. Not needed while PolyU measures 8.3e-6 directly, but needed for any FMR beyond what a dataset can count.
- CompCode's `omega` (vein-width scale) has not been tuned yet.

## 5. Proposed wording for Report 2 (palm vein findings, for Duarte to review)

> **The suite target is met on PolyU NIR, the largest public set, and the value is measurable** (4.5 million impostor pairs, about 37 expected false matches at 8.3e-6): CompCode FNMR 0.62 % (95 % CI 0.07-1.15 %), 0.23 % with two retries. PolyU's NIR band, however, shows palm lines as well as veins, and its reader holds the hand with pegs.
>
> **On pure veins captured contactless the target is not met.** On CASIA 940 (940 nm, two sessions) every method degrades by about two orders of magnitude (CompCode EER 5.03 %). This drop mixes two causes we cannot separate with public data: free hand placement, which a hand guide addresses, and the absence of palm lines, which it does not.
>
> **The decisive check is therefore our own reader**: CompCode on images from the chosen sensor, with the hand guide, in the acquisition protocol of Section 3. Until then the suite result is a strong indication, not a guarantee.

And in the conclusions, restrict "the protocol is validated against the literature" to the iris until CompCode is reproduced on Tongji.
