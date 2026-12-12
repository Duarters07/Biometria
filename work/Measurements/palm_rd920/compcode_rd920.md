# CompCode on RD920 images

Frames: 35 with a ROI, 5 without. Volunteers: 1. ROI method: valleys. Thresholds from configs/recognizer.yaml (PolyU NIR dev).

| Pairs | Count | Mean | Min | Max | Accepted at suite threshold | Accepted at vault threshold |
|---|---|---|---|---|---|---|
| Genuine (same hand) | 291 | 0.294 | 0.119 | 0.452 | 82.8 % (FNMR 17.2 %) | 83.8 % (FNMR 16.2 %) |
| Other palm | 304 | 0.453 | 0.418 | 0.475 | 0.00 % (FMR) | 0.00 % (FMR) |
| PolyU genuine (ref.) | 9000 | 0.275 | 0.131 | 0.425 | | |
| PolyU impostors (ref.) | 4482000 | 0.453 | 0.362 | 0.492 | | |

Genuine FNMR by condition pair (same hand):

| Conditions | Pairs | Mean distance | FNMR suite | FNMR vault |
|---|---|---|---|---|
| dim / dim | 16 | 0.322 | 31.2 % | 25.0 % |
| dim / free | 80 | 0.312 | 18.8 % | 18.8 % |
| dim / guided | 35 | 0.318 | 17.1 % | 11.4 % |
| free / free | 73 | 0.284 | 21.9 % | 21.9 % |
| free / guided | 74 | 0.278 | 10.8 % | 10.8 % |
| guided / guided | 13 | 0.233 | 0.0 % | 0.0 % |

Pairs that matter for a door (FNMR for genuine, false matches for impostors):

| Pairs | Count | Mean | Suite | Vault |
|---|---|---|---|---|
| Genuine, different sessions | 0 | | | |
| Impostor, different persons | 0 | | | |
| Other hand, same person | 304 | 0.453 | 0 of 304 (FMR < 0.99 %) | 0 of 304 (FMR < 0.99 %) |

With a rotation search of +-15 degrees (thresholds recalibrated on PolyU NIR dev, configs/rotation_search.yaml: suite 0.3703, vault 0.3861):

| Pairs | Mean | Min | FNMR / FMR suite | FNMR / FMR vault |
|---|---|---|---|---|
| Genuine | 0.286 | 0.119 | 11.3 % | 10.0 % |
| Other palm | 0.439 | 0.415 | 0.00 % | 0.00 % |

Frames without a ROI: palm_P01_guided_L_1.bmp (fingers_closed), palm_P01_guided_L_2.bmp (fingers_closed), palm_P02_dim_R_5.bmp (fingers_closed), palm_P02_free_L_3.bmp (fingers_closed), palm_P03_free_L_2_fail.bmp (capture failed (out of range))

Other-palm pairs are few and come from few people: the FMR here is indicative only;
the FMR at 8.3e-6 can only be measured on PolyU.
