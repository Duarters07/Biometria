# 05 - Cancelable templates for CompCode (ISO/IEC 24745)

Report 2 lists template protection as *designed, not implemented*. This document describes what
is implemented in `src/palm_vault/protection.py`, how it is evaluated
(`scripts/protection_eval.py`, quick checks in `scripts/smoke_protection.py`) and what the results
say. The iris (ArcIris) counterpart is in `work/Algorithms/Iris/docs/` (section 7 here summarises it).

## 1. What is protected, and from what

| | |
|---|---|
| Asset | The CompCode template of every enrolled palm: a 32 x 32 map of 3-bit orientation codes (3 072 bits) plus a validity mask. |
| Threat 1 | The template database is copied (insider, backup, server breach). |
| Threat 2 | The suite database and the vault database are both leaked and an attacker tries to link the same person across them. |
| Threat 3 | A person leaves, or a template is suspected stolen: it must be deletable (GDPR Art. 17) or replaceable. |
| Legal hook | Lei 58/2019, Art. 28 no. 6: only *representations* of biometric data may be used, and the process must not allow reversal (to be confirmed in the consolidated text). |
| Threat 4 | The key is stolen **together with** the templates. Measured in section 4: the transform does **not** protect against this. |
| Out of scope | Presentation attacks (PAD, separate task). |

## 2. Design

**Keys.** One 32-byte master key per zone (suite, vault). The key of one person in one zone is
`HMAC-SHA256(master_zone, "zone | user_id | revision" | salt)`, so:

- suite and vault keys differ for the same person (unlinkability);
- *revoking* a person = new salt and revision, the other users are untouched;
- *deleting* a person (Art. 17) = drop the salt: the key can no longer be derived (crypto-shredding).

This replaces "one key per zone" of Report 2, which would force re-enrolling everybody on every
revocation.

**Transform.** Every random choice comes from SHAKE-256 (FIPS 202) keyed with that key, with one
stream per purpose. It does not use numpy's generators: their streams are not guaranteed stable
between versions, and a changed stream would silently invalidate every stored template
(`smoke_protection.py` has a known-answer test for this).

| Scheme | Stored template | What it does |
|---|---|---|
| `perm_xor` | 1 024 cells x 3 bits | Keyed permutation of the 1 024 cells, of the 3 bits inside each cell, and a keyed XOR pad. **Default.** |
| `bloom_b2`, `bloom_b4` | 18 432 / 4 608 bits | Optional hardening (section 4b). For every 2x2 / 4x4 block of cells, a 72-bit filter records which pairs of neighbouring orientations occur in the block (36 horizontal + 36 vertical, after Rathgeb et al.); all filter bits are then permuted and XOR-ed with a keyed pad. The block's cell layout is not stored, so the code cannot be read back exactly. |

Rejected after measurement (kept in the code only for the record, `--rejected` flag):
`perm_xor_sub50` (keep a keyed half of the cells: costs accuracy and does not stop reconstruction,
section 4) and `perm_xor_fold2` (XOR of bit pairs: EER 4 %).

**Matching.** CompCode searches 81 translations (+-4 cells). A stored template cannot be shifted
after permutation, so the **live probe** is shifted in memory, each shifted copy is transformed
with the claimed identity's key, and the Hamming distance is computed in the protected domain.
The stored template is never unprotected. A permutation and an XOR are Hamming isometries, so
`perm_xor` returns *exactly* the unprotected distance. The Bloom schemes use the normalised Hamming
distance of the filters, minimum over +-2 cell shifts (their thresholds must be calibrated again,
the distance scale is different).

## 3. Results (PolyU NIR, test persons, 9 000 genuine and 300 000 sampled impostor pairs)

The same pairs are used for every row. The FNMR thresholds are set on this same sample, so the
numbers compare the schemes with each other; the reported suite and vault figures (thresholds from
dev) are in Report 2. FNMR at FMR 1e-4 rests on 30 impostor pairs.

| Scheme | EER % | FNMR % @ FMR 1e-3 | FNMR % @ FMR 1e-4 | d' |
|---|---|---|---|---|
| raw CompCode | 0.09 | 0.08 | 0.26 | 6.16 |
| **`perm_xor`** | **0.09** | **0.08** | **0.26** | **6.16** (largest score difference to raw: 0) |
| `bloom_b2` | 0.18 | 0.27 | 0.57 | 4.71 |
| `bloom_b4` | 0.47 | 0.97 | 2.07 | 4.73 |
| *rejected:* `perm_xor_sub50` | 0.17 | 0.21 | 0.46 | 5.84 |
| *rejected:* `perm_xor_fold2` | 3.99 | 11.53 | 17.73 | 2.71 |

- **Accuracy:** `perm_xor` costs nothing. The Bloom schemes cost accuracy: `bloom_b2` raises FNMR at
  FMR 1e-4 from 0.26 % to 0.57 %, `bloom_b4` to 2.07 % (the vault allots 5 % FRR to three
  modalities together, the suite 2 % to the palm). Folding bits is not usable: XOR-ing two noisy
  bits roughly doubles the bit error.
- **Revocability:** genuine probes against an old template with a new key score like impostors
  (`perm_xor` 0.477 vs 0.453; `bloom_b2` 0.497, `bloom_b4` 0.490); at the threshold of FMR 1e-3 the
  match rate is 0.00 % for all of them (0.1 % is what unrelated pairs give).
- **Unlinkability** (the same person in the suite and in the vault database, 4 000 mated and about
  4 000 non-mated pairs, Gomez-Barrero et al. 2018): D_sys is 0.026-0.027 for the three schemes,
  equal to the noise floor of 0.024-0.026 obtained with shuffled labels. For unprotected
  templates it is 0.999 (the control: the metric does detect linkable templates).

**CASIA 940 (contactless, 100 persons, 795 genuine pairs, 150 000 impostor pairs)** gives the
same picture on a harder dataset:

| Scheme | EER % | FNMR % @ FMR 1e-3 | FNMR % @ FMR 1e-4 |
|---|---|---|---|
| raw CompCode | 5.03 | 12.96 | 20.25 |
| `perm_xor` | 5.03 | 12.96 | 20.25 |
| `perm_xor_sub50` | 5.03 | 15.09 | 22.14 |
| `perm_xor_fold2` | 16.48 | 37.86 | 44.53 |

Unlinkability D_sys is 0.041 (`perm_xor`), 0.046 (`sub50`) and 0.028 (`fold2`) against a floor of
0.025: slightly above the floor for two schemes. With only 100 persons the 4 000 mated pairs are
repeated draws from few people (not independent), so this is probably sample size, but we did not
check it. Revocability: 0.00 % match rate for `perm_xor` and `sub50`; 0.50 % for `fold2` is 4 of
795 pairs. Reproduce with `--dataset casia_ms940 --split all --impostors 150000`.

## 4. If the key is stolen together with the templates (measured)

A cancelable transform protects a leaked **database**. It does not protect when the **key** leaks
as well. Script: `scripts/protection_attack.py`. The attacker holds the victim's protected template
and key, reconstructs a code and injects it as a probe; success = the matcher accepts it against
the victim's other genuine captures (PolyU test, 9 000 captures; thresholds from raw CompCode at
FMR 1e-3 and 1e-4: 0.405 and 0.388; a real genuine user is accepted 99.9 % / 99.7 %).

| Attacker knows | Rest filled | Accepted % (FMR 1e-3) | Accepted % (FMR 1e-4) |
|---|---|---|---|
| 100 % of cells (`perm_xor`) | - | 99.9 | **99.7** |
| 50 % (rejected `sub50`) | nearest known cell | 99.7 | 99.1 |
| 50 % | random | 81.1 | 53.5 |
| 25 % | nearest known cell | 98.4 | 93.4 |
| 12.5 % | nearest known cell | 70.4 | 39.4 |
| 0 % | random | 0.0 | 0.0 |
| `bloom_b2` (key + filter, hill climbing, 51 % of cells recovered) | - | 65.2 | **33.0** |
| `bloom_b4` (key + filter, hill climbing, 38 % of cells recovered) | - | 51.2 | **19.5** |

**Conclusions.**
1. With key and template, `perm_xor` is fully broken: the attacker recovers the exact code.
2. Dropping cells (`sub50`) is not a protection: orientation fields are smooth, and half of the
   cells (even a quarter) are enough to pass. Rejected, and not presented as irreversible.
3. The Bloom schemes are a real improvement but not a solution: with key and filter the attacker
   still gets accepted 33 % (`b2`) / 19.5 % (`b4`) of the time at FMR 1e-4 with a simple
   hill-climbing reconstruction (one attack model; a smarter one may do better). They are far
   from the 1e-4 an honest impostor gets, and they cost accuracy (section 3).
4. For any transform, an attacker who can inject data **after** it replays the stored protected
   template, with or without the key. What stops that is the system around the transform.

**What the design therefore relies on (to be decided and priced by the group):**

| Layer | Stops | Needs |
|---|---|---|
| Keyed cancelable transform, one key per user and zone | A leaked database being read, linked across zones, or reused after revocation | Done and measured (sections 2-3) |
| **HSM** holding the zone master keys and deriving each user key inside (only the derived user key, or only the transformed probe, leaves it) | Key theft together with the database (the case above) | One HSM (a cluster of two for availability), to be priced in the BOM |
| Template database encrypted at rest with a separate storage key | A copy of the disk | Software, no extra hardware |
| **Matching on the server**, in a trusted component. The reader (Rakinda RD920) only captures; its on-board matcher is not used, because it would bypass our transform. Captures reach the server over mutual TLS with reader identity, and liveness is checked at the sensor | Injection of a reconstructed or replayed code | Proposed here, to be confirmed by the group; CompCode and ArcIris run on the server |
| Revocation: new key version and re-enrolment, old template deleted | Continued use after a suspected leak | Done (`KeyStore.revoke`) |

Honest limit: if an attacker controls the matcher and the keys, no template transform helps,
because he can feed the matcher what he likes. The biometric itself is also not recoverable by
re-keying, only the stored form is renewed.

## 5. Other limitations to state in the report

1. The prototype's `KeyStore.save` writes the master keys in clear text: demo only.
2. `perm_xor_sub50` and `perm_xor_fold2` were tested and rejected (section 4 and section 3).
3. Only CompCode (palm vein) is covered here, with one enrolled sample per template. Iris is in
   section 7.
4. D_sys uses a histogram estimate (40 bins) and is compared with a shuffled-label floor because
   a finite sample never gives exactly 0. The definition (local measure from the likelihood ratio,
   zero where LR <= 1, global value = expectation over mated scores, equal priors) matches the
   framework of Gomez-Barrero et al. (IEEE T-IFS 2018; preprint
   [arXiv 2311.04633](https://arxiv.org/abs/2311.04633)) as summarised in a web search; read the
   paper's equations before quoting them, since the formula is written slightly differently across papers.
5. Evaluated on public images with ROI already extracted. The cost on the Rakinda RD920 frames
   (free hand pose gave 42.9 % FNMR) has not been measured; `perm_xor` is an isometry, so it should
   add nothing, but that is a consequence, not a measurement.
6. Cost of the `perm_xor` scheme at the door: about 1.7 ms per comparison against 0.6 ms raw
   (laptop, one core, 81 shifts), so 12 comparisons stay far below the 2 s limit.

## 6. How to run

```bash
# from work/Algorithms/Palm_Vein/, with the project environment (docs/03_How_To_Run.md)
python scripts/smoke_protection.py                    # seconds
python scripts/protection_eval.py --dataset polyu_nir --split test --impostors 300000   # about 40 min, 10 workers
python scripts/protection_attack.py --dataset polyu_nir --split test                    # few minutes
```

Outputs go to `results/protection/` (git-ignored). The script deletes the raw templates it writes
temporarily when it finishes.

## 7. Iris (summary; details in `work/Algorithms/Iris/docs/04_Template_Protection.md`)

Same four measurements on ArcIris embeddings (GMBAMU, 17 819 genuine and 100 000 impostor pairs):

| Scheme | FNMR % @ FMR 1e-4 (raw 0.93) | Revoked key: match % | D_sys (floor ~0.03) | Key + template stolen: accepted % @ FMR 1e-4 |
|---|---|---|---|---|
| `rot` (keyed rotation) | 0.93 | 0.00 | 0.025 | 98.9 |
| `iom_512_16` | 1.14 | 0.00 | 0.031 | 98.7 |
| `biohash_256` | 2.01 | 0.00 | 0.030 | 93.0 |
| `biohash_128` | 5.16 | 0.00 | 0.025 | 41.4 |

Same conclusion as for the palm: the transforms give revocation and unlinkability at (almost)
no accuracy cost, and none of them survives theft of key and template without paying more
accuracy than the vault can afford (BioHashing 128: 5.2 % FNMR on the iris alone).
