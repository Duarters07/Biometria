# System Architecture — Box 6 Diagram
## Project 5 · Access Control System for Executive Management & High-Security Vault

**Group 1:** Duarte Santos (113304) · Tiago Garcia · Miguel Reis · Diogo Silva
**Version:** 0.2 (draft) — 2026-10-06
**Consistent with:** `02_Modality_Matrix_and_Fusion.md` (iris-only suite, iris + palm vein vault)

> **Update after Report 2 (2026-12-03).** This document is the Report 1 design. Since Presentation 1
> the suite uses **palm vein alone** (one gesture, within 2 s), not two irises. The vault is unchanged:
> left iris AND right iris AND palm vein, decision level. Measured values (Report 2, section 4):
>
> | Zone | Design | Measured | Status |
> |---|---|---|---|
> | Suite | palm vein, FMR 8.3e-6, FNMR <= 2 % | CompCode on PolyU NIR test: FNMR 0.62 %, FAR 12 x 3e-6 = 3.6e-5; RD920 with free pose: 43 % | met on PolyU, open on RD920 |
> | Vault FAR | 4 x 9e-10 x 1e-4 = 3.6e-13 | 4 x 3.7e-5 x 3.7e-5 x 1.1e-4 = 6e-13 (1.8e-12 with 2 retries) | met |
> | Vault FRR | 3.03 % (estimate) | 13.1 % in one try, 4.07 % with 2 retries (ArcIris FNMR 7.44 % per eye) | met with retries |
>
> Sections about an iris suite (multi-instance AND at the suite, tau_suite) are kept as history only.
> The current numbers are in `Reports/Report_02` and in `work/Algorithms/*/docs`.

> **Read §0 first.** Both zones use **two eyes**. The vault is *not* a single-eye design.
> One binocular camera = **one sensor, two instances**.

---

## 0. Sensor ≠ instance (read before the diagrams)

The single most common misreading of this architecture is that the vault uses one eye.
It does not. The confusion comes from conflating **hardware units** with **biometric
instances**.

A **binocular iris camera is one sensor that captures two instances** — left and right
iris — in a **single capture event, from a single glance**. The fusion node in the
diagrams fuses the two IrisCodes coming out of that one camera. There is no such thing
as a "multi-instance sensor".

Mapped onto the Ross (2006) taxonomy:

| Category | Definition | Used here? |
|---|---|---|
| Multi-**sensor** | same trait, **different sensors** | ❌ no |
| Multi-**instance** | same trait, same sensor, **different body instances** | ✅ **yes — left iris / right iris, in BOTH zones** |
| Multi-**algorithm** | same sample, different matchers | ❌ no |
| Multi-**sample** | several samples of the same instance | ✅ at enrolment only |
| Multi-**modal** | **different traits** | ✅ vault only — iris + palm vein |

**Hardware and user-effort count:**

| Zone | Sensors (hardware) | Instances / traits | Fusion | User gestures |
|---|---|---|---|---|
| **Suite** | 1 × binocular iris camera (on-the-move) | left iris + right iris | multi-instance, decision level (AND) | **0** — just walk past |
| **Vault** | 1 × binocular iris camera + 1 × palm vein reader | (left iris + right iris) + palm vein | multi-instance **nested in** multimodal, decision level (AND) | **2** — one glance, one palm |

Two zones, **two sensors in total**; three instances at the vault. This is what keeps
the design inside the €20,000 budget (C-02): **the vault's second factor is the other
eye, not a third device.**

### Why the second eye is in the design

It is **not** needed to reach FAR ≤ 1e-9 — a single eye at FMR 1e-6 combined with palm
vein already gives FAR_sys = 4e-10 ✓. The second eye is there for three other reasons:

1. **It converts a binding constraint into a design freedom.** With one eye you are
   *forced* to the tight end of the DET curve just to meet the FAR target, and FNMR
   explodes: FRR reaches **6.08 %**, breaching assumption A-03 (≤ 5 %). With two eyes
   the FMR headroom can be spent *relaxing* each eye's threshold, buying back FRR. This
   is exactly what constraint C-01 (the "Catch") demands.
2. **It costs zero user friction.** Binocular capture is simultaneous — one glance, not
   two scans. It does cost money: a binocular unit is dearer than a monocular one, so it
   is a BOM line against C-02.
3. **Left and right irides are statistically independent** (Daugman) — as unrelated as
   two different people's irides — so the FMR multiplication is defensible rather than
   assumed.

### What the second eye does NOT buy

**It adds nothing against presentation attacks.** An attacker who can forge one iris can
forge two: same photo session, same printed contact lens, essentially zero marginal cost.
Against the vault's real adversary, two eyes are worth the same as one.

That is precisely why **palm vein** is in the vault design. It supplies what multi-instance
fusion structurally cannot: **attack-surface diversity** — an internal trait requiring
living, perfused tissue, which cannot be photographed or lifted from a surface.

| Fusion type | Buys | Does not buy |
|---|---|---|
| Multi-instance (two eyes) | cheap statistical margin → spent on lowering FRR | spoof resistance (zero) |
| Multimodal (iris + palm vein) | attack-surface diversity → the actual defence | — |

### Answering the client's objection

The memo names our design as an example of what it does *not* want:

> *"If I deploy a system that is overly complex (e.g., 3 biometric factors + **dual eye
> scanning**) for the 4 signatories, they will simply leave the vault door unlocked."*

The rebuttal, which must appear in the report: the client is conflating **actions the
user performs** with **information the system extracts from a single action**. Binocular
capture is one glance. The vault asks for **two gestures in total** — glance, then palm —
not four. And because the second eye is spent lowering FRR, it makes the system *less*
irritating, not more.

### Operational edge case

With an AND across both eyes and N = 4, a signatory who permanently loses the use of one
eye (surgery, injury, prosthesis) would be locked out for good. **Mitigation:** a
documented per-subject fallback to single-eye at a tightened threshold (FMR 1e-6), which
still yields FAR_sys = 4e-10 ✓. Costs that individual some FRR; preserves the security
requirement.

---

## 1. Full architecture (for the written reports)

```mermaid
flowchart TB

  %% ========================= EXECUTIVE SUITE =========================
  subgraph SUITE["EXECUTIVE SUITE · Floor 15 · N = 12 · FAR ≤ 1e-4 · FRR ≤ 2% · t &lt; 2 s"]
    direction TB
    A1["<b>Iris camera — 1 unit</b><br/><b>BINOCULAR: both eyes</b><br/>on-the-move · NIR<br/>single capture event"]
    A2["Quality assessment + PAD<br/>NIR reflectance · pupil hippus"]
    A3["Feature extraction<br/>IrisCode L + IrisCode R<br/>2 instances, 1 sensor"]
    A4["Matcher — left eye<br/>1:N over 12 · FMR 1e-4"]
    A5["Matcher — right eye<br/>1:N over 12 · FMR 1e-4"]
    A6{"<b>MULTI-INSTANCE FUSION</b><br/>decision level · AND<br/>threshold τ_suite"}
    A7["FMR_comp = 1e-8<br/><b>FAR_sys = 12 × 1e-8 = 1.2e-7</b> ✓<br/>FRR = 1.89% ✓"]
    A1 --> A2
    A2 --> A3
    A3 --> A4
    A3 --> A5
    A4 --> A6
    A5 --> A6
    A6 --> A7
  end

  %% ============================== VAULT ==============================
  subgraph VAULT["VAULT · Floor -2 · N = 4 · FAR ≤ 1e-9 · 50 lux"]
    direction TB
    B1["<b>Iris camera — 1 unit</b><br/><b>BINOCULAR: both eyes</b><br/>stop-and-stare · NIR<br/>single capture event"]
    B2["<b>Palm vein sensor</b><br/>NIR · contactless"]
    B3["Quality + PAD<br/>NIR reflectance · hippus"]
    B4["Quality + PAD<br/>liveness largely intrinsic<br/>internal trait"]
    B5["Feature extraction<br/>IrisCode L + IrisCode R<br/>2 instances, 1 sensor"]
    B6["Feature extraction<br/>vein pattern"]
    B7{"<b>MULTI-INSTANCE AND</b><br/>left eye × right eye<br/>3e-5 × 3e-5 = 9e-10"}
    B8["Matcher — palm vein<br/>1:N over 4 · FMR 1e-4"]
    B9{"<b>MULTIMODAL AND</b><br/>decision level<br/>threshold τ_vault"}
    B10["FMR_comp = 9e-14<br/><b>FAR_sys = 4 × 9e-14 = 3.6e-13</b> ✓<br/>FRR = 3.03% · 2 gestures · ~5 s"]
    B1 --> B3
    B2 --> B4
    B3 --> B5
    B4 --> B6
    B5 --> B7
    B6 --> B8
    B7 --> B9
    B8 --> B9
    B9 --> B10
  end

  %% ========================== SHARED BACK END =========================
  DB[("<b>PROTECTED TEMPLATE DB</b><br/>cancelable transform<br/>one key per zone<br/>revoke = destroy key<br/>on-premises · GDPR Art. 9")]
  DEC["<b>ACCESS DECISION</b>"]
  LOG[("Audit log<br/>every attempt")]
  OK(["GRANT<br/>door unlocks"])
  NO(["DENY"])
  EXC["<b>Supervised exception</b><br/>security officer · dual control<br/><b>NEVER a PIN fallback</b>"]

  A7 --> DEC
  B10 --> DEC
  DB -.->|enrolled<br/>templates| A4
  DB -.->|enrolled<br/>templates| A5
  DB -.->|enrolled<br/>templates| B7
  DB -.->|enrolled<br/>templates| B8
  DEC --> OK
  DEC --> NO
  DEC --> LOG
  NO --> EXC

  %% ============================= STYLING =============================
  classDef sensor fill:#dae8fc,stroke:#6c8ebf,stroke-width:2px,color:#000
  classDef fusion fill:#ffe6cc,stroke:#d79b00,stroke-width:2px,color:#000
  classDef result fill:#d5e8d4,stroke:#82b366,stroke-width:1px,color:#000
  classDef store  fill:#e1d5e7,stroke:#9673a6,stroke-width:2px,color:#000
  classDef danger fill:#f8cecc,stroke:#b85450,stroke-width:2px,color:#000

  class A1,B1,B2 sensor
  class A6,B7,B9 fusion
  class A7,B10,OK result
  class DB,LOG store
  class EXC,NO danger
```

### What the diagram is asserting

| Element | Why it is there |
|---|---|
| **One binocular camera per zone** | **One sensor, two instances.** Both eyes arrive from the same unit in the same capture event. The diagram branches *after* the sensor, not before — see §0. |
| **Quality + PAD before feature extraction** | Module 3 processing chain. A bad sample must be rejected or recaptured *before* it reaches the matcher, not after. |
| **Two separate matchers at the suite** | Makes the multi-instance fusion visible. The "second factor" is the other eye, not a second sensor — this is what keeps the design inside €20,000. |
| **Nested fusion at the vault** | Multi-instance AND (two eyes) sits *inside* multimodal AND (iris + palm vein). Two different fusion types in one path, from only two hardware units. |
| **1:N on every matcher** | There is no credential to declare identity (F-GLB-01), so every comparison is 1:N. This is where the N multiplier enters. |
| **Different τ per zone** | Same sensor family, different operating point on the DET curve. Choosing τ per zone is the core design decision. |
| **One DB, one key per zone** | Non-linkability (C-03): a suite template cannot be matched against a vault template, nor against any external database. |
| **Supervised exception, not a PIN** | A PIN fallback would reintroduce the exact vector of incident #2. |

---

## 2. Simplified version (to hand-draw on the A3)

The diagram above has too many boxes for a handwritten A3. Draw this instead — it keeps
every point that earns marks and drops the rest:

```
         SUITE (fl.15)  N=12              VAULT (fl.-2)  N=4
     ┌────────────────────────┐      ┌────────────────────────┐
 S   │ 1 IRIS CAM, BINOCULAR  │      │ 1 IRIS CAM, BINOCULAR  │
 E   │  -> L eye + R eye      │      │  -> L eye + R eye      │
 N   │  on-the-move, NIR      │      │ + 1 PALM VEIN  (NIR)   │
 S   │  0 gestures            │      │  2 gestures            │
     └───────────┬────────────┘      └───────────┬────────────┘
                 │                                │
           QUALITY  +  PAD                 QUALITY  +  PAD
                 │                                │
          FEATURE EXTRACTION              FEATURE EXTRACTION
                 │                                │
     ┌───────────┴────────────┐      ┌───────────┴────────────┐
     │  MULTI-INSTANCE  AND   │      │  multi-inst AND (eyes) │
     │  L x R                 │      │  3e-5 x 3e-5 = 9e-10   │
     │  1e-4 x 1e-4 = 1e-8    │      │   nested in            │
     │  τ_suite               │      │  MULTIMODAL AND        │
     └───────────┬────────────┘      │  9e-10 x 1e-4 = 9e-14  │
                 │                   │  τ_vault               │
                 │                   └───────────┬────────────┘
   FAR = 12 x 1e-8 = 1.2e-7 ✓         FAR = 4 x 9e-14 = 3.6e-13 ✓
   FRR = 1.89 %  ✓   t < 2 s            FRR = 3.03 %  2 gestures
                 │                                │
                 └───────────────┬────────────────┘
                                 │
                  ┌──────────────────────────────┐
                  │  PROTECTED TEMPLATE DB       │
                  │  cancelable · 1 key per zone │
                  │  revoke = destroy key        │
                  └──────────────┬───────────────┘
                                 │
                    DECISION  +  AUDIT LOG
                                 │
                    reject → SUPERVISED EXCEPTION
                             (never a PIN)
```

**Drawing tips for the A3:**
- Box 6 is 820 × 470 px in the template — the largest. The diagram should fill roughly
  the top two thirds, leaving the bottom third for the FAR/FRR measurement note and the
  three risk bullets.
- Draw the two columns first, then the shared block underneath. The visual symmetry
  *is* the argument: same pipeline, two different operating points.
- Write the four arithmetic results (`1e-8`, `1.2e-7`, `9e-14`, `3.6e-13`) in a second
  colour. They are the single most important thing on the page.
- **Draw one box per physical sensor, and branch L/R *inside* it.** If you draw two
  separate eye boxes at the top, anyone reading the A3 will assume two cameras and the
  whole budget argument collapses. Write "1 unit" next to each sensor box.
- If asked in the presentation "why two eyes at the vault?", the answer is **not**
  "for more security" — it is "to relax the thresholds and lower FRR at zero extra
  gestures". See §0.

---

## 3. Enrolment and revocation (supporting diagram)

Useful for project question 5 (Privacy & GDPR). Optional on the A3; include in Report 2.

```mermaid
flowchart LR
  E1["Supervised enrolment<br/>security officer present<br/>controlled conditions"]
  E2["Multi-sample capture<br/>several samples per instance"]
  E3["Quality gate<br/>reject poor samples<br/>measure FTE"]
  E4["Feature extraction"]
  E5{"Cancelable transform<br/>T(template, key_zone)"}
  K[("Key store<br/>key_suite · key_vault")]
  E6[("Protected template DB<br/>no raw biometrics stored")]
  R["<b>Executive departs</b>"]
  R2["Destroy that subject's<br/>protected templates"]
  R3["<b>Right to be forgotten</b><br/>satisfied — GDPR Art. 17"]
  C["<b>DB compromised?</b>"]
  C2["Attacker holds only<br/>transformed templates"]
  C3["Re-issue with a new key<br/>old templates become useless<br/>no raw iris/vein recoverable"]

  E1 --> E2 --> E3 --> E4 --> E5 --> E6
  K -.-> E5
  R --> R2 --> R3
  C --> C2 --> C3

  classDef sec fill:#e1d5e7,stroke:#9673a6,stroke-width:2px,color:#000
  classDef good fill:#d5e8d4,stroke:#82b366,color:#000
  class E5,K,E6 sec
  class R3,C3 good
```

> **Point to make explicitly in the report:** this is what makes biometrics survivable.
> A stolen card is replaced; a stolen iris is not. The cancelable transform restores
> **revocability** — the property biometrics otherwise lacks — and the per-zone key
> delivers **non-linkability**, which is precisely what C-03 demands.

---

## 4. Caveat

Every numeric value in these diagrams is a provisional placeholder from
`03_Modality_Matrix_and_Fusion.md` §B.3, pending datasheet verification under
ISO/IEC 19795 (constraint C-05). **Do not hand-write a figure onto the A3 that you
cannot source** — that is the exact failure the client complains about in the memo.
