# 04 - Cancelable ArcIris templates (ISO/IEC 24745)

Counterpart of `work/Algorithms/Palm_Vein/docs/05_Template_Protection.md`; read that file for the
threat model, the key hierarchy (per-user, per-zone keys derived from a master key held in an HSM)
and the system-level defences. Code: `src/iris_vault/protection.py`; evaluation:
`scripts/protection_eval_iris.py`.

## 1. What is protected

The ArcIris template is a 512-d float embedding compared with the angle between vectors. The
same four properties as for the palm are measured: accuracy retention, revocability,
unlinkability (suite vs vault database, D_sys) and the stolen-key-plus-template attack.

## 2. Schemes

All random material comes from SHAKE-256 keyed with the per-user key (stable across library
versions, unlike numpy generators).

| Scheme | Stored template | Idea |
|---|---|---|
| `rot` | 512 floats | Keyed random orthogonal rotation. An isometry: the angle between two templates does not change. |
| `biohash_128`, `biohash_256` | m bits | BioHashing (Teoh et al.): sign of the projection on m keyed orthonormal directions; Hamming distance. |
| `iom_256_8`, `iom_512_16` | 256 / 512 indices | Index-of-Max hashing (Jin et al.): q keyed random permutations of the embedding, take the index of the maximum in the first p entries; distance = fraction of different indices. |

## 3. Results (GMBAMU, 253 persons, 4 326 images, 17 819 genuine and 100 000 sampled impostor pairs)

Same pairs for all rows. Thresholds are taken from the same sample, so the table compares schemes
with each other; it is not the suite/vault operating point (that is in Report 2, with the CASIA-Thousand figures).

| Scheme | EER % | FNMR % @ FMR 1e-3 | @ 1e-4 | @ 3e-5 | d' |
|---|---|---|---|---|---|
| raw ArcIris | 0.63 | 0.77 | 0.93 | 1.15 | 6.41 |
| `rot` | 0.63 | 0.77 | 0.93 | 1.15 | 6.41 (identical) |
| `biohash_128` | 1.35 | 2.83 | 5.16 | 7.10 | 5.07 |
| `biohash_256` | 0.93 | 1.43 | 2.01 | 2.82 | 5.67 |
| `iom_256_8` | 0.75 | 1.07 | 1.54 | 1.81 | 5.24 |
| `iom_512_16` | 0.71 | 0.87 | 1.14 | 1.40 | 4.84 |

| Scheme | Revoked key: match % @ FMR 1e-3 (unrelated = 0.1) | D_sys (noise floor) | Key + template stolen: attacker accepted % @ FMR 1e-4 | @ 3e-5 |
|---|---|---|---|---|
| `rot` | 0.00 | 0.025 (0.029) | 98.9 | 98.7 |
| `biohash_128` | 0.00 | 0.025 (0.029) | 41.4 | 9.2 |
| `biohash_256` | 0.00 | 0.030 (0.027) | 93.0 | 87.6 |
| `iom_256_8` | 0.00 | 0.028 (0.027) | 97.7 | 96.5 |
| `iom_512_16` | 0.00 | 0.031 (0.027) | 98.7 | 98.2 |
| raw (control) | - | **0.992** (0.030) | - | - |

The attack: the attacker holds key and stored template, reconstructs an embedding
(`protection.reconstruct`: exact inverse for `rot`, back-projection for BioHashing, sum of the
winning rows for IoM) and injects it; accepted % is measured against another capture of the
victim (1 000 victims), thresholds of raw ArcIris at that FMR.

## 4. Reading the numbers

- **`rot` costs nothing and is exactly invertible**: it is the iris counterpart of `perm_xor`.
  Revocation and unlinkability work, theft of key and template is a full break (98.9 %).
- **`iom_512_16` keeps most of the accuracy** (FNMR 1.14 % at FMR 1e-4, against 0.93 % raw) and
  has the same revocation/unlinkability; but with key and template stolen it is also broken
  (98.7 %), because the winning indices still reveal enough of the embedding for this
  reconstruction.
- **`biohash_128` is the only scheme that clearly resists the key + template attack** (41 % at
  FMR 1e-4, 9 % at 3e-5), but at 5.2 % FNMR at FMR 1e-4 it does not fit the vault: the vault has
  to meet 5 % FRR for **three** modalities, so the iris alone cannot take it.
  `biohash_256` loses most of that protection (93 %) for 2 % FNMR.
- So, as for the palm, **no scheme combines "no accuracy cost" with "safe when key and template
  leak"**. The protection that matters in that case is the system around the transform (HSM,
  matching on the server, authenticated channel, liveness; see the palm document, section 4).
- Recommended default: `rot` (or `iom_512_16`, if a non-invertible-looking stored form is wanted
  for the database at rest, accepting about 0.2 points more FNMR); decision to be taken by the group.

## 5. Limits

1. One dataset (GMBAMU), one embedding model, one attack model per
   scheme. The suite/vault operating thresholds (CASIA-Thousand, FNMR 7.44 % at FMR 3e-5 in
   Report 2) were not re-measured with the transform; `rot` is an isometry so it must give the
   same figures, the others were measured only on GMBAMU.
2. The keyed matrices are generated on the fly (0.1-0.4 s per key on one VM core). In production they
   are derived in the HSM / matching service and cached in memory per session; not measured at
   12 simultaneous people.
3. D_sys uses 40-bin histograms and a shuffled-label noise floor; the values 0.025-0.031 are at
   the floor within sampling noise.
4. Iris images used here are public (GMBAMU, CASIA-Iris-Interval); nothing of the student's own
   captures was used.

## 6. How to run

On Linux (the group pipeline uses `fork`), with the ArcIris embeddings already extracted
(`docs/03_How_To_Run.md`):

```bash
python scripts/protection_eval_iris.py --dataset gmbamu --impostors 100000 --attack-victims 1000
```

Output (git-ignored): `results/protection/gmbamu/summary.{md,json}`.
