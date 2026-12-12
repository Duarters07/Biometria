# CompCode template protection on polyu_nir (test)

Same pairs for every row. Threshold for FNMR fixed on the same sample (comparison between schemes only; the project's dev/test thresholds are in the Report).

| Scheme | Impostor pairs | EER % | FNMR % @ FMR 1e-3 | FNMR % @ FMR 1e-4 | d' | max abs score diff vs raw |
|---|---|---|---|---|---|---|
| raw | 300000 | 0.09 | 0.08 | 0.26 | 6.16 | 0 |
| perm_xor | 300000 | 0.09 | 0.08 | 0.26 | 6.16 | 0 |
| bloom_b2 | 300000 | 0.18 | 0.27 | 0.57 | 4.71 | 0.4 |
| bloom_b4 | 300000 | 0.47 | 0.97 | 2.07 | 4.73 | 0.2 |

## Revocability (old template, new key)

| Scheme | mean distance | impostor mean | match rate % @ FMR 1e-3 (unrelated: 0.1) |
|---|---|---|---|
| perm_xor | 0.477 | 0.453 | 0.00 |
| bloom_b2 | 0.497 | 0.087 | 0.00 |
| bloom_b4 | 0.490 | 0.301 | 0.00 |

## Unlinkability (suite vs vault database)

| Scheme | mean mated | mean non-mated | D_sys | noise floor |
|---|---|---|---|---|
| raw | 0.256 | 0.453 | 0.999 | 0.026 |
| perm_xor | 0.500 | 0.500 | 0.026 | 0.026 |
| bloom_b2 | 0.500 | 0.500 | 0.027 | 0.025 |
| bloom_b4 | 0.500 | 0.500 | 0.027 | 0.024 |
