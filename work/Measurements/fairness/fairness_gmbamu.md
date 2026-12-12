# Fairness of ArcIris on GMBAMU-Iris (sex and age)

Threshold 1.2068 (vault, FMR 3e-5 on CASIA-Thousand dev). FMR within the group (both persons in it). 95 % CI of the FNMR: bootstrap over persons (1000 resamples). Excluded as probable duplicate identities: 5 person pairs (more than 20 % of their image pairs match); false matches before exclusion: 551.

| Group | Persons | Genuine pairs | FNMR [95 % CI] | FMR within group |
|---|---|---|---|---|
| female | 98 | 6142 | 0.65 % [0.00, 1.94] | 1.7e-04 (108 of 622807) |
| male | 151 | 11317 | 1.11 % [0.32, 2.20] | 3.8e-05 (67 of 1759489) |
| age 21-50 | 175 | 12997 | 0.92 % [0.15, 2.10] | 1.1e-04 (267 of 2352779) |
| age <= 20 | 49 | 2677 | 0.45 % [0.04, 1.24] | 3.8e-05 (5 of 131291) |
| age > 50 | 29 | 2145 | 1.59 % [0.00, 3.57] | < 4.7e-05 (0 of 64170) |

GMBAMU differs from CASIA in sensor and capture, so its absolute FNMR is not the vault FNMR: only the differences between groups are read. Skin tone is not labelled in any dataset we use.
