# Attacker with protected template + key (injected reconstructed probe)

9000 victim captures. Thresholds (raw CompCode, FMR 1e-3 / 1e-4): {'0.001': 0.4051335414498786, '0.0001': 0.3884920634920635}. A real genuine user is accepted {'0.001': 99.92222222222222, '0.0001': 99.71111111111111} % of the time.

| Cells known exactly | Fill of the rest | Mean distance | Accepted % (FMR 1e-3) | Accepted % (FMR 1e-4) |
|---|---|---|---|---|
| 0.0 % | random | 0.475 | 0.0 | 0.0 |
| 12.5 % | random | 0.466 | 0.0 | 0.0 |
| 25.0 % | random | 0.442 | 0.4 | 0.0 |
| 50.0 % | random | 0.387 | 81.1 | 53.5 |
| 75.0 % | random | 0.331 | 99.4 | 97.7 |
| 100.0 % | random | 0.275 | 99.9 | 99.7 |
| 12.5 % | nearest | 0.394 | 70.4 | 39.4 |
| 25.0 % | nearest | 0.352 | 98.4 | 93.4 |
| 50.0 % | nearest | 0.315 | 99.7 | 99.1 |
| 75.0 % | nearest | 0.295 | 99.8 | 99.6 |
| 100.0 % | nearest | 0.275 | 99.9 | 99.7 |
| bloom_b2 (key + stored filter; 51 % of cells recovered) | hill climbing | 0.397 | 65.2 | 33.0 |
| bloom_b4 (key + stored filter; 38 % of cells recovered) | hill climbing | 0.405 | 51.2 | 19.5 |
