# Vault fusion on public data

Iris: CASIA-Iris-Thousand (binocular presentations), palm: PolyU NIR (virtual users). Script: work/Algorithms/Iris/scripts/fuse_vault.py.

## Counts

| Split | Presentations | Subjects | Iris genuine pairs | Iris impostor pairs | Palm genuine | Palm impostor |
|---|---|---|---|---|---|---|
| dev | 4982 | 500 | 22338 | 12385333 | 9000 | 4482000 |
| test | 4970 | 500 | 22230 | 12325735 | 9000 | 4482000 |

## Left/right correlation (Pearson)

| | Genuine | Impostor |
|---|---|---|
| dev | 0.433 | 0.124 |
| test | 0.460 | 0.122 |

## Rules on test (FRR with 0 / 1 / 2 retries, mean of 20 virtual-user pairings)

Thresholds chosen on dev for vault FAR 1e-09 / 10 (margin), reported on test. kappa (joint / product of the eyes, dev) = 5.2.

| Rule | Vault FAR | FAR, palm fully spoofed (per attempt) | FRR 0 / 1 / 2 retries |
|---|---|---|---|
| AND, Report 2 thresholds | 5.7e-12 (kappa x product) | 4.7e-09 | 13.13 % / 5.47 % / 2.89 % |
| AND, Pareto (eye FMR 1.0e-03, palm 1.0e-06) | 6.3e-11 (kappa x product) | 5.2e-06 | 7.68 % / 2.71 % / 1.36 % |
| SUM, no spoof limit | 5.9e-11 (convolution, test), 1.1e-10 with fitted tails | 1.4e-02 | 1.08 % / 0.24 % / 0.07 % |
| SUM, spoof limit 0.0001 | 4.8e-10 (convolution, test), 1.8e-10 with fitted tails | 4.1e-05 | 4.64 % / 1.38 % / 0.54 % |
| SUM, spoof limit 1e-05 | 4.8e-10 (convolution, test), 1.7e-10 with fitted tails | 8.8e-06 | 6.35 % / 2.10 % / 0.91 % |
| SUM, spoof limit 1e-06 | 4.0e-10 (convolution, test), 2.5e-10 with fitted tails | 2.3e-06 | 8.35 % / 3.03 % / 1.41 % |

Chosen (spoof limit 1e-05): iris floor at FMR 0.001 per eye, palm floor at FMR 0.1, palm weight 0.5, tau 12.00.

## Iris pair tail: empirical joint vs product of the marginals (dev impostors)

| x | P(sL+sR >= x) joint | independence |
|---|---|---|
| 0 | 5.01e-01 | 4.98e-01 |
| 2 | 9.72e-02 | 8.15e-02 |
| 4 | 5.63e-03 | 3.10e-03 |
| 6 | 9.57e-05 | 2.80e-05 |
| 8 | 8.88e-07 | 6.58e-08 |
| 10 | 0.00e+00 | 2.89e-11 |
| 12 | 0.00e+00 | 0.00e+00 |
| 14 | 0.00e+00 | 0.00e+00 |
| 16 | 0.00e+00 | 0.00e+00 |
| 18 | 0.00e+00 | 0.00e+00 |
| 20 | 0.00e+00 | 0.00e+00 |
