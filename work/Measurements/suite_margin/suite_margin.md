# Suite margin: CompCode on PolyU NIR, with and without the rotation search

Script: work/Algorithms/Palm_Vein/scripts/suite_margin.py. Threshold fixed on dev so that 12 x (retries + 1) x FMR <= 1e-4; FMR and FNMR read on test (250 hands, 4.48 M impostor pairs). FNMR with retries uses the per-hand model of scripts/retry_analysis.py.

| Matching | Retries | Threshold (dev) | FMR test | Suite FAR | FNMR 0 / 1 / 2 retries |
|---|---|---|---|---|---|
| one alignment | 0 | 0.3726 | 2.7e-06 | 3.2e-05 | 0.62 % / 0.29 % / 0.23 % |
| one alignment | 1 | 0.3690 | 1.1e-06 | 2.7e-05 | 0.70 % / 0.32 % / 0.25 % |
| one alignment | 2 | 0.3669 | 8.9e-07 | 3.2e-05 | 0.82 % / 0.36 % / 0.30 % |
| rotation search | 0 | 0.3703 | 5.6e-06 | 6.7e-05 | 0.59 % / 0.30 % / 0.23 % |
| rotation search | 1 | 0.3674 | 4.0e-06 | 9.6e-05 | 0.74 % / 0.36 % / 0.30 % |
| rotation search | 2 | 0.3659 | 3.1e-06 | 1.1e-04 | 0.77 % / 0.36 % / 0.30 % |

Chosen for the suite: rotation search, threshold 0.3674, at most 1 retry (FAR 9.6e-5, FNMR 0.74 % in one try, 0.36 % with the retry).
