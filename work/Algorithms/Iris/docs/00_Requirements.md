# 00 - Requirements for the Iris Algorithm

Iris is used only at the vault: 4 signatories, both eyes, and access only if **left iris AND right iris AND palm vein** all match. The vault design (Report 1) assumes, per eye:

| Quantity     | Design value | Limit before the vault fails |
|--------------|--------------|------------------------------|
| FMR per eye  | 3e-5         | 5e-5                         |
| FNMR per eye | 0.78 %       | 1.80 %                       |

The limits come from the vault targets (FAR <= 1e-9 with x10 vendor margin, FRR <= 5 %), assuming palm vein at FMR 1e-4 / FNMR 0.5 %. If the palm vein figures change, these limits change too.

## What the algorithm must do

| ID      | Requirement                                                                                                  | Why                                        |
|---------|--------------------------------------------------------------------------------------------------------------|--------------------------------------------|
| R-IR-01 | Reach FNMR <= 1.80 % per eye at FMR 3e-5, on a public NIR database                                           | Vault FRR <= 5 %                           |
| R-IR-02 | Count every image it fails to segment as a rejection (FTA), never drop it                                    | Real users at the door experience it       |
| R-IR-03 | Score left and right eye separately                                                                          | The design multiplies the two eyes         |
| R-IR-04 | Tolerate head rotation, eyelids, eyelashes, reflections and glasses                                          | Normal capture conditions                  |
| R-IR-05 | Run in under 1 s on a laptop (2 eyes x 4 templates)                                                          | Vault friction (C-01)                      |
| R-IR-06 | Be open-source, runnable by us, and not trained on the images we test on                                     | We must control and audit it (C-05)        |

## How we will measure it

- Tune on half of the subjects, report on the other half (split by subject, never by image).
- Report the DET curve, EER, FNMR at FMR 1e-4 and 3e-5, and FTA.
- The test set must have at least 1e6 impostor comparisons, otherwise FMR 3e-5 cannot be measured (CASIA-Thousand test has 2.5e6, see `configs/protocol.yaml`).

## How the algorithm is chosen

On CASIA-Thousand test, failures counted as rejections, threshold fixed on dev at FMR 3e-5:

1. **FNMR <= 1.80 %** per eye; among the algorithms that pass, the lowest FNMR wins.
2. If none passes, the lowest FNMR wins and the gap to 1.80 % is reported (Report 2 then revisits the vault operating point).
3. Tie-breakers: lower FTA, consistent results on the other datasets, shorter time per image.

## Out of scope

- Presentation attack detection (separate block of the architecture).
- Replacing the commercial reader. Our algorithm is a reference to check the vendor's numbers.
