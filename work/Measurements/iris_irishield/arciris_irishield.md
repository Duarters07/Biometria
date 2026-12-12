# ArcIris on IriShield MK 2120U images

Images: 46, persons: 4 (P11, P12, P13, P14). Threshold 1.2068 from configs/recognizer.yaml (CASIA-Thousand dev, FMR 3e-5 per eye).

| Pairs | Count | Mean | Min | Max | Result at the threshold |
|---|---|---|---|---|---|
| Genuine (same eye) | 132 | 0.920 | 0.385 | 1.428 | FNMR 22.0 % |
| Impostor (other person, same eye side) | 378 | 1.524 | 1.349 | 1.679 | 0 of 378 (FMR < 0.79 %) |
| Other eye, same person | 150 | 1.475 | 1.352 | 1.615 | 0 of 150 (FMR < 2 %) |
| CASIA genuine (ref.) | 44730 | 0.867 | 0.210 | 1.638 | FNMR 7.4 % |
| CASIA impostors (ref.) | 2500000 | 1.518 | 1.088 | 1.883 | |

By condition (images, FTA, genuine pairs within the condition):

| Condition | Persons | Images | FTA | Genuine pairs | FNMR |
|---|---|---|---|---|---|
| contacts | 1 | 10 | 0 | 20 | 0.0 % |
| glasses | 1 | 9 | 0 | 16 | 43.8 % |
| normal | 3 | 27 | 0 | 51 | 2.0 % |

Genuine pairs by condition pair (enrolled in one, presented in the other):

| Conditions | Pairs | Mean distance | FNMR |
|---|---|---|---|
| contacts / contacts | 20 | 0.630 | 0.0 % |
| glasses / glasses | 16 | 1.178 | 43.8 % |
| glasses / normal | 45 | 1.169 | 46.7 % |
| normal / normal | 51 | 0.732 | 2.0 % |

Genuine pairs across sessions: 0 (one session so far).

Few persons: the FMR here is indicative only; FMR 3e-5 can only be measured on CASIA-Thousand.
