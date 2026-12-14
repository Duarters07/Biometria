# System Architecture
## Project 5 · Access Control System for Executive Management & High-Security Vault

**Group 1:** Duarte Santos (113304) · Tiago Garcia (114184) · Miguel Reis (108545) · Diogo Silva (108212)
**Version:** 0.3 — 2026-12-14 (replaces the Report 1 diagram of 2026-10-06)
**Consistent with:** `Reports/Report_02` (suite with palm vein) and the Report 3 measurements in `work/Measurements/`

> **Current design in one line.** The **suite** opens with **palm vein alone** (one gesture). The
> **vault** fuses **left iris, right iris and palm vein** at score level (weighted sum with a minimum
> per trait). Templates are stored only in protected (cancelable) form, with one key per person
> and per zone.

---

## 0. What changed since Report 1

| Stage | Suite | Vault fusion | Why it changed |
|---|---|---|---|
| Report 1 | Iris, both eyes (multi-instance AND) | L iris AND R iris AND palm vein | — |
| Report 2 | **Palm vein alone** | AND, as in Report 1 | Feedback on Presentation 1: capturing both irises (stop, align, focus, retry) risks the 2 s limit; palm vein is one gesture |
| Report 3 | Palm vein alone | **Weighted sum with floors** | Measured on CASIA-Thousand + PolyU: the vault FRR roughly halves (13.1 % → 6.35 % in one try) while the FAR stays below 1e-9. The two eyes are **not** independent for impostors (kappa = 5.2), so the AND product of Report 2 was optimistic |

The cost of the suite change: the suite is **single-modality**, so palm vein alone must reach
FMR 8.3e-6 per comparison (FAR 1e-4 over N = 12) at FRR <= 2 %.

---

## 1. Sensors and instances

One sensor can give more than one instance: a binocular iris camera captures both eyes in one glance.

| Zone | Sensors (hardware) | Instances | Fusion | User gestures |
|---|---|---|---|---|
| **Suite** (floor 15) | 1 palm vein reader (Rakinda RD920, contactless, 850 nm) with a hand guide | 1 palm | none | **1**: hold the palm over the reader |
| **Vault** (floor −2) | 1 binocular iris camera + 1 palm vein reader (RD920) | left iris + right iris + palm | score level, weighted sum with floors | **2**: one glance, one palm |

The iris tests used an IriTech IriShield MK 2120U, which is **monocular**: one eye per capture.
The design keeps a binocular camera (one glance for both eyes); with a monocular one the vault
takes three gestures.

---

## 2. Full architecture

```mermaid
flowchart TB

  subgraph SUITE["EXECUTIVE SUITE · floor 15 · N = 12 · FAR ≤ 1e-4 · FRR ≤ 2 % · t < 2 s"]
    direction TB
    S1["<b>Palm vein reader (RD920)</b><br/>contactless, NIR 850 nm<br/>hand guide + pose hints"]
    S2["Quality gate + liveness<br/>distance, saturation, sharpness,<br/>fingers spread"]
    S3["ROI from finger valleys<br/>→ CompCode (Kong & Zhang 2004)<br/>rotation search ±15°"]
    S4["Match 1:N over 12<br/>protected templates"]
    S5{"<b>Threshold</b><br/>FMR 8.3e-6 per comparison<br/>max. 1 retry"}
    S1 --> S2 --> S3 --> S4 --> S5
  end

  subgraph VAULT["VAULT · floor −2 · N = 4 · FAR ≤ 1e-9 · 50 lux"]
    direction TB
    V1["<b>Iris camera</b><br/>binocular, NIR<br/>one glance"]
    V2["<b>Palm vein reader (RD920)</b>"]
    V3["Quality gate + liveness<br/>pupil reaction, NIR reflectance"]
    V4["Quality gate + liveness"]
    V5["ArcIris L + ArcIris R<br/>(embeddings)"]
    V6["CompCode"]
    V7["Scores against each of the 4 signatories<br/>normalised (median / MAD of impostors)"]
    V8{"<b>Per-candidate fusion</b><br/>s_L ≥ f_I, s_R ≥ f_I, s_P ≥ f_P<br/>and s_L + s_R + w·s_P ≥ τ<br/>max. 2 retries"}
    V1 --> V3 --> V5 --> V7
    V2 --> V4 --> V6 --> V7
    V7 --> V8
  end

  DB[("<b>Protected template DB</b><br/>palm: keyed permutation + XOR<br/>iris: keyed orthogonal rotation<br/>one key per person and zone")]
  KS[("<b>HSM</b> (primary + spare)<br/>zone master keys<br/>separate from the DB")]
  DEC["<b>Access decision</b>"]
  LOG[("Audit log<br/>every attempt, no images")]
  OK(["GRANT"])
  NO(["DENY"])
  EXC["<b>Supervised exception</b><br/>security officer<br/><b>never a PIN</b>"]

  S5 --> DEC
  V8 --> DEC
  DB -.-> S4
  DB -.-> V7
  KS -.-> DB
  DEC --> OK
  DEC --> NO
  DEC --> LOG
  NO --> EXC
```

### What the diagram asserts

| Element | Why |
|---|---|
| Suite has no fusion | One gesture within 2 s; palm vein alone meets the FAR on public data |
| Hand guide and pose hints on the reader | On RD920 frames the hand pose drives the errors (Section 4) |
| Quality gate before matching | A poor capture is retaken, not rejected: acquisition, not matching, causes most errors |
| Per-candidate fusion | The three scores are combined **against the same signatory**; a mixed identity can never open the vault |
| Floors per trait | Bound what one spoofed trait buys: with a fully faked palm the FAR per attempt is still 8.8e-6 |
| One key per person and zone | Suite and vault templates cannot be linked; one person is revoked or deleted without touching the others |
| Matching on the server, master keys in an HSM | Readers send only features; keys never leave the HSM and are stored apart from the templates |
| Supervised exception, never a PIN | A PIN fallback would bring back the vector of the second intrusion |

---

## 3. Decision rules and operating points

### Suite

| Item | Value | Source |
|---|---|---|
| Algorithm | CompCode (our reimplementation of Kong & Zhang 2004), chosen among 4 | `Algorithms/Palm_Vein/docs/01_Algorithms.md` |
| Threshold | 0.3726 (FMR 8.3e-6, PolyU dev); 0.3703 with the ±15° rotation search | `configs/recognizer.yaml`, `configs/rotation_search.yaml` |
| FAR | 12 × 3e-6 = **3.6e-5** (PolyU test) | Report 2 |
| FNMR | **0.62 %** on PolyU test (contact reader with pegs) | Report 2 |
| On our RD920 (1 volunteer) | FNMR **17.2 %** (finger-valley ROI), **11.3 %** with rotation search; 5 of 40 frames without a ROI (4 with fingers closed) | `Measurements/palm_rd920/compcode_rd920.md` |
| Capture time | 1.66 s mean from 1 m (8 of 10 under 2 s) | `Measurements/palm_rd920/summary.md` |
| Retries | **At most 1**: each retry is one more impostor chance, 2 × 3.6e-5 = 7.2e-5; with 2 retries 1.08e-4 > 1e-4 | — |

### Vault

| Item | Value | Source |
|---|---|---|
| Rule | Weighted sum with floors (spoof limit 1e-5 per attempt) | `Measurements/fusion/fusion.md` |
| Normalisation | per trait: s = (median − d) / (1.4826 · MAD) of dev impostors | `Algorithms/Iris/scripts/fuse_vault.py` |
| Floors, weight, threshold | iris floor at FMR 1e-3 per eye, palm floor at FMR 0.1, palm weight w = 0.5, τ = 12 | `fusion.json` (chosen) |
| FAR | **4.8e-10** for the whole vault: 4 signatories × 3 attempts (1 try + 2 retries) × FAR per comparison. Convolution of the impostor score distributions on test; 1.7e-10 with fitted tails | `fusion.md`, `fuse_vault.py` (`N_CAND, N_ATT = 4, 3`) |
| FAR with a fully spoofed palm | 8.8e-6 per attempt | `fusion.md` |
| FRR | **0.91 % with the 2 retries allowed** (6.35 % / 2.10 % after 1 / 2 attempts; mean of 20 virtual-user pairings) | `fusion.md` |
| Retries | **At most 2** (3 attempts), then supervised exception. The threshold τ was chosen on dev for FAR 1e-9 / 10 already counting the 3 attempts | `fuse_vault.py` |
| Data | Iris: CASIA-Iris-Thousand (binocular captures). Palm: PolyU NIR. Virtual users: iris of one person + palm of another | `fusion.md` |
| Left/right iris correlation | genuine 0.46, impostor 0.12 (Pearson, test); joint tail 5.2 × the product of the eyes | `fusion.md` |

> **Margin.** τ was chosen on dev for a vault FAR of 1e-10 (1e-9 with a 10× margin), already for
> 3 attempts. On test the convolution gives 4.8e-10: still below 1e-9, but the margin that is left
> is about 2×, not 10×. The test tails are heavier than the dev tails; the fitted-tail estimate
> (1.7e-10) is the sensitivity check.

---

## 4. Enrolment, revocation and deletion

```mermaid
flowchart LR
  E1["Supervised enrolment<br/>security officer present"]
  E2["Several captures per trait<br/>quality gate"]
  E3["Template<br/>CompCode / ArcIris"]
  K["Person key = HMAC-SHA256(zone master key,<br/>zone | person | revision | salt)"]
  E4{"Keyed transform<br/>palm: permutation + XOR<br/>iris: orthogonal rotation"}
  DB[("Protected template DB<br/>no images, no raw templates")]
  R["Revoke one person<br/>(suspected theft)"]
  R2["New revision and salt<br/>→ re-enrol that person only"]
  D["Person leaves<br/>(GDPR Art. 17)"]
  D2["Delete templates and salt<br/>→ key can never be derived again"]

  E1 --> E2 --> E3 --> E4 --> DB
  K -.-> E4
  R --> R2
  D --> D2
```

| Property (ISO/IEC 24745) | Measured | Source |
|---|---|---|
| No accuracy loss | Palm: EER 0.09 % with and without the transform (PolyU). Iris: EER 0.63 % with and without (GMBAMU) | `Measurements/template_protection/` |
| Revocability | Old template vs new key: 0.00 % matches at FMR 1e-3 | idem |
| Unlinkability (suite vs vault) | D_sys 0.026 (palm), 0.025 (iris), at the noise floor; 0.999 without protection | idem |
| Key and template stolen together | **Not protected**: ~99 % accepted. Master keys live in an HSM, apart from the DB. Bloom filters are the optional hardening (palm: 33 % accepted at FMR 1e-4, at some accuracy cost) | `palm_polyu_attack.md`, `Algorithms/Palm_Vein/docs/05_Template_Protection.md` |

---

## 5. Limits of these numbers

- **Suite:** measured on PolyU NIR, a contact reader with pegs whose images also show palm lines.
  On pure veins captured contactless (CASIA 940) CompCode has EER 5.03 %; on our RD920 the
  genuine rejections depend on the hand pose. The hand guide is the design answer; the RD920
  tests used one volunteer, so they show trends, not rates (ISO/IEC 19795-1).
- **Vault:** virtual users assume iris and palm are independent (different organs and sensors);
  the two eyes are measured together, not assumed independent. FAR values at 1e-10 are estimates
  from score distributions, not counted false matches.
- **Iris sensor:** tested monocular with 4 persons (FNMR 2 % without glasses, 44 % with glasses):
  ask users to remove glasses at the vault.
- **PAD:** countermeasures chosen per sensor, not yet tested (printed palm images fooled a palm vein
  reader in 65 % of attempts in the literature).
