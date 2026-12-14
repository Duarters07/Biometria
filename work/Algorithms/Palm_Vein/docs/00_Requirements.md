# 00 - Requirements for the Palm Vein Algorithm

Palm vein is used in both zones, with different roles:

| Zone  | Role                                  | N  | Per-comparison FMR       | FNMR limit                  |
|-------|---------------------------------------|----|--------------------------|-----------------------------|
| Suite | Only modality (1:N over 12 members)   | 12 | 1e-4 / 12 = **8.3e-6**   | **2 %** (suite FRR)         |
| Vault | Third trait, score-level fusion with both irises | 4  | **1e-4** in Report 2 (AND); now a floor at FMR 0.1 + weighted sum | 0.5 % assumed in Report 1 |

The suite is the harder case: palm vein alone must reach FMR 8.3e-6, with no other modality to help. The vault value only has to be measured and fed into the vault FRR (measured: 0.24 %, used as PALM_FNMR = 0.0024 in the iris retry analysis of Report 2). In Report 3 the vault fuses the palm score with both iris scores (`work/Algorithms/Iris/scripts/fuse_vault.py`): vault FAR 4.8e-10, FRR 0.91 % with 2 retries (`work/Measurements/fusion/fusion.md`).

## What the algorithm must do

| ID      | Requirement                                                                     | Why                                   |
|---------|---------------------------------------------------------------------------------|---------------------------------------|
| R-PV-01 | FNMR <= 2 % at FMR 8.3e-6, on a public NIR palm vein database                   | Suite FRR <= 2 % with palm vein alone |
| R-PV-02 | Report FNMR at FMR 1e-4 for the vault                                           | Input of the vault FRR                |
| R-PV-03 | Count every image it cannot process as a rejection (FTA)                        | Real users at the door                |
| R-PV-04 | Tolerate the shifts of a contactless capture (search over displacements)        | Normal capture conditions             |
| R-PV-05 | Run in well under 2 s per attempt on a laptop                                   | Suite friction (< 2 s)                |
| R-PV-06 | Be a published, tested algorithm: existing code used as published where it exists, otherwise reimplemented from the paper and checked against a published result; never trained on the test images | Professor's guidance (base the work on existing algorithms, "real" and tested), audit (C-05) |

## How we measure it

- Three datasets (see [01_Algorithms](01_Algorithms.md#3-datasets)). The choice is made on **PolyU NIR**, the largest: 500 palms, two sessions, persons split 50/50 into dev (thresholds) and test (results).
- Genuine = same hand of the same person; on PolyU and CASIA 940 **only pairs from different sessions** (the same hand on another day, the realistic case). Impostor = different persons, any hand.
- PolyU test has 4.5e6 impostor pairs: FMR 8.3e-6 corresponds to about 37 false matches, measurable ("ok" by the rule of 3 / 30). MMU (4.7e5, about 4) and CASIA 940 (1.6e5) are consistency checks. Bootstrap 95 % intervals over persons are reported.
- DET curve, EER, FNMR at FMR 8.3e-6 and 1e-4, FTA, d'.

## How the algorithm is chosen

On PolyU NIR test, failures counted, thresholds fixed on dev:

1. **Suite: FNMR <= 2 % at FMR 8.3e-6**; among those, the lowest FNMR wins.
2. If none passes, the lowest suite FNMR wins and the gap is reported (the suite then needs retries or a better capture).
3. Tie-breakers: lower vault FNMR at FMR 1e-4, lower FTA, shorter time.

## Out of scope

PAD (printed vein images reached SFAR 65 % in Tome & Marcel 2015: a separate block), template protection, fusion.
