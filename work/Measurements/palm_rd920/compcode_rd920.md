# CompCode on RD920 images

Frames: 39 with a ROI, 1 without. Volunteers: 1. Thresholds from configs/recognizer.yaml (PolyU NIR dev).

| Pairs | Count | Mean | Min | Max | Accepted at suite threshold | Accepted at vault threshold |
|---|---|---|---|---|---|---|
| Genuine (same hand) | 361 | 0.355 | 0.157 | 0.469 | 57.1 % (FNMR 42.9 %) | 62.3 % (FNMR 37.7 %) |
| Other palm | 380 | 0.448 | 0.413 | 0.479 | 0.00 % (FMR) | 0.00 % (FMR) |
| PolyU genuine (ref.) | 9000 | 0.275 | 0.131 | 0.425 | | |
| PolyU impostors (ref.) | 4482000 | 0.453 | 0.362 | 0.492 | | |

Genuine FNMR by condition pair (same hand):

| Conditions | Pairs | Mean distance | FNMR suite | FNMR vault |
|---|---|---|---|---|
| dim / dim | 20 | 0.394 | 70.0 % | 60.0 % |
| dim / free | 95 | 0.372 | 57.9 % | 52.6 % |
| dim / guided | 50 | 0.387 | 60.0 % | 54.0 % |
| free / free | 81 | 0.343 | 35.8 % | 32.1 % |
| free / guided | 95 | 0.340 | 28.4 % | 22.1 % |
| guided / guided | 20 | 0.271 | 0.0 % | 0.0 % |

With a rotation search of +-15 degrees (diagnostic, threshold not recalibrated):

| Pairs | Mean | Min | FNMR / FMR suite | FNMR / FMR vault |
|---|---|---|---|---|
| Genuine | 0.310 | 0.157 | 18.8 % | 16.3 % |
| Other palm | 0.436 | 0.406 | 0.00 % | 0.00 % |

Frames without a ROI: palm_P03_free_L_2_fail.bmp (capture failed (out of range))

Other-palm pairs are few and come from few people: the FMR here is indicative only;
the FMR at 8.3e-6 can only be measured on PolyU.
