# Modality Selection & Fusion Architecture

> Project 5: Access Control System for Executive Management & High-Security Vault

- **Depends on:** `01_Requirements_Specification.md` (requirement IDs used throughout)
- **Report 02**

> **Update for Report 3 (2026-12-14).** This document is the Report 1 design, kept as history.
> The current architecture is in `03_Architecture_Diagram.md`. What changed:
>
> 1. **Suite:** palm vein alone (one gesture, within 2 s), not two irises (since Presentation 1).
>    Parts B.5 and B.7 (iris suite, multi-instance AND, tau_suite) are history only.
> 2. **Vault:** left iris, right iris and palm vein are fused at **score level** (weighted sum with a
>    floor per trait, per candidate), no longer decision-level AND (Report 2). Measured on
>    CASIA-Iris-Thousand + PolyU NIR (`work/Measurements/fusion/fusion.md`).
> 3. **Independence (B.2, B.8):** the two eyes are **not** independent for impostors: the joint tail
>    is 5.2 × the product of the eyes (Pearson 0.12 impostor, 0.46 genuine). The FAR products in
>    Part B are therefore optimistic; the vault FAR is now measured from the score distributions.
> 4. **Templates:** one key per person and per zone (HMAC of the zone master key, kept in an HSM),
>    not one key per zone (`work/Algorithms/Palm_Vein/docs/05_Template_Protection.md`).
>
> | Zone | Report 1 design | Report 2 (AND) | Current (Report 3) |
> |---|---|---|---|
> | Suite FAR | 12 × 8.3e-6 = 1e-4 | 12 × 3e-6 = 3.6e-5 (PolyU test) | same, max. 1 retry (2 retries would give 1.08e-4) |
> | Suite FNMR | <= 2 % | 0.62 % PolyU; RD920 free pose 43 % | 0.62 % PolyU; RD920 17.2 % (finger-valley ROI), 11.3 % with rotation search |
> | Vault FAR | 3.6e-13 | 6e-13 (1.8e-12 with 2 retries), assuming independent eyes | **4.8e-10** with 2 retries (convolution, test); 1.7e-10 with fitted tails |
> | Vault FRR | 3.03 % (estimate) | 13.1 % in one try, 4.07 % with 2 retries | **6.35 % in one try, 0.91 % with 2 retries** |

# PART A - Modality Selection

## A.1 The seven factors and the rating convention

Os fatores biométricos são critérios fundamentais definidos por especialistas para avaliar a qualidade e a utilidade de uma característica física ou comportamental (como impressão digital, íris ou reconhecimento facial) para a identificação e a segurança de pessoas. Os 7 fatores são:

| Factor             | Question it answers                                 |
|--------------------|-----------------------------------------------------|
| **Universality**   | Does every person possess the trait?                |
| **Uniqueness**     | Does it differ sufficiently between people?         |
| **Permanence**     | Is it stable over time?                             |
| **Collectability** | Can it be measured quantitatively and conveniently? |
| **Performance**    | Achievable accuracy, speed, robustness?             |
| **Acceptability**  | Will users willingly present it?                    |
| **Circumvention**  | How easily can the system be fooled?                |

## A.2 Baseline matrix

H = High, M = Medium, L = Low. Scored with **Circ. resistance** (higher = better).

> **Provenance — state this when challenged.** The seven *factors* are Jain's, and we
> verified the definitions in the course bibliography (Jain 2008, §1, item 7; Ross 2006,
> §1, item 7). The H/M/L *ratings* below are **not** in any of the three books we hold —
> we checked all three. They reproduce the widely-cited comparison table attributed to
> **Jain, Ross & Prabhakar (2004), "An Introduction to Biometric Recognition", IEEE
> TCSVT 14(1)**, which is not in our bibliography, so we have *not* verified them against
> the primary source. Two further caveats:
> - The **Face (3D / NIR)** row is **ours**; the original table has a single "Face" row.
>   Our Face (2D visible) row is the original one.
> - The original scores *circumvention* (ease of imitation; high = bad). We invert it to
>   *resistance* so that in this table high is always good. Every value in the last column
>   is therefore flipped relative to the source.
>
> Report 2 replaces these letters with measured figures from NIST IREX / FRVT / FpVTE.
> Until then the matrix is a **screening tool, not evidence** — which is exactly how C-05
> requires us to treat anything we have not measured.

| Modality          | Univ. | Uniq. | Perm. | Collect. | Perf. | Accept. | Circ. res. |
|-------------------|:-----:|:-----:|:-----:|:--------:|:-----:|:-------:|:----------:|
| Fingerprint       | M     | H     | H     | M        | H     | M       | M          |
| Face (2D visible) | H     | L     | M     | H        | L     | H       | **L**      |
| Face (3D / NIR)   | H     | M     | M     | H        | M     | H       | M          |
| Iris              | H     | H     | H     | M        | H     | **L**   | **H**      |
| Palm vein         | M     | M     | M     | M        | M     | M       | **H**      |
| Hand geometry     | M     | M     | M     | H        | M     | M       | M          |
| Voice             | M     | L     | L     | M        | L     | H       | L          |
| Gait              | M     | L     | L     | H        | L     | H       | M          |

## A.3 Contextual re-scoring for FinCorp

The scenario changes the weight *and sometimes the value* of several factors. Each adjustment below is tied to a requirement or constraint ID.

### Factors that matter little here

- **Universality** - the population is 12 known, cooperative, adult employees, not the general public. A trait that fails for 1 % of humanity is irrelevant if it works for these 12. *Enrolment is supervised (A-02) and exceptions are visible immediately.*
- **Acceptability** - normally the Achilles heel of iris. But these are 12 employees under a **Board mandate**, not volunteers. Acceptability is downgraded from a veto to a change-management issue. It does **not** vanish: **C-01** says that if they dislike the system they will bypass it. Acceptability is re-expressed as **friction**, which we measure in *number of user actions* and *seconds*.

### Factors that dominate here

- **Performance** - because of the 1:N penalty (**D-EXE-01**, **D-VLT-01**), the FMR  requirement per comparison is 12× / 4× harsher than the headline figure.
- **Circumvention resistance** - **F-GLB-01** removed every non-biometric factor. The biometric *is* the whole security perimeter. There is no second line of defence.
- **Collectability under 50 lux** (**C-07**) - anything relying on ambient visible light is structurally disadvantaged at the vault.

> ### ⚠️ Correction: 50 lux is *not* irrelevant to iris
>
> It is tempting to dismiss C-07 for iris because the sensor supplies its own NIR
> illumination (700–900 nm), so the **image forms correctly** at 50 lux. That much is
> true. But ambient *visible* light controls **pupil dilation**, and dilation is a
> documented cause of iris matching degradation — Daugman's rubber-sheet normalisation
> compensates radially, but the tissue deformation is non-linear and not fully undone
> (Hollingsworth, Bowyer & Flynn, *Pupil dilation degrades iris biometric performance*,
> CVIU 2009).
>
> Concrete risk: 50 lux is a dim corridor; a typical office is 300–500 lux. Enrol in a
> bright office and verify at the vault and you get a **dilation mismatch between
> gallery and probe**, raising FNMR precisely where our threshold is tightest.
>
> **Mitigations, cheapest first:**
> 1. A small controlled white-LED panel on the vault reader to fix pupil size at a
>    reference value. Solves it at source, negligible cost.
> 2. Perform enrolment **at the vault**, under operating illumination.
> 3. Use pupil-to-iris ratio as a quality metric and recapture when out of band.
>
> This is a **design requirement for the vault reader**, not a footnote.

### Re-scored

> applied by zone

#### **Vault (floor −2): N=4, FAR_comp ≤ 2.5e-10, 50 lux, friction must stay low**

| Modality | Verdict | Reasoning tied to the scenario |
|---|---|---|
| **Iris** | **selected** | Highest uniqueness of any practical trait; NIR illumination means **C-07 (50 lux) does not degrade the image** — but it does affect the *pupil*, see the note below; high circumvention resistance; two eyes available (multi-instance fusion at no extra user effort). Acceptability cost absorbed (4 users, Board mandate). |
| **Palm vein** | **selected** | **Internal** trait - cannot be lifted from a glass or photographed; NIR is immune to **C-07**; contactless - low friction (**C-01**); physically unrelated to the eye - **independence assumption defensible**. |
| Fingerprint | rejected | Memo explicitly flags failure after hand washing; latent prints are **left on every surface in the building** - worst circumvention profile for a vault; FTE on worn fingers. |
| Face | rejected | Insufficient uniqueness to contribute at 1e-10; client already burned (**C-05**); 50 lux penalises visible-light capture. |
| Hand geometry, voice, gait | rejected | Uniqueness far too low for FAR 1e-9. Voice/gait additionally suffer high temporal variability. |

#### **Executive Suite (floor 15): N=12, FAR_comp ≤ 8.3e-6, FRR ≤ 2 %, t < 2 s**

| Modality | Verdict | Reasoning tied to the scenario |
|---|---|---|
| **Iris (both eyes)** | **selected** | Only trait that reaches the required FMR **without a second sensor** (cheapest way to satisfy **C-02**); contactless and requires no deliberate user action - serves **P-EXE-03** and **C-01**. |
| Face (3D/NIR) | **upgrade path** | Fast and frictionless, but: the client was burned by exactly this (**C-05**) and it carries the project's main **C-06 demographic-fairness** risk. Retained as the documented score-level upgrade if iris-only FNMR proves too high in practice. |
| Fingerprint | rejected | Directly contradicts the memo's hand-washing complaint; requires a deliberate stop-and-touch action, which costs seconds against **P-EXE-03**. |
| Palm vein | rejected *here* | Excellent trait, but requires a deliberate gesture at a fixed sensor - acceptable for 1–2 vault accesses/week, **not** for a peak-hour flow under 2 s. |

---

# PART B - Fusion Architecture

## B.1 Where the fusion happens (Ross 2006 taxonomy)

Two orthogonal axes. Both must be stated explicitly in the report.

**Sources of information:**

| Type | Meaning | Used here |
|---|---|---|
| Multi-sensor | Same trait, different sensors | - |
| Multi-algorithm | Same sample, different matchers | - |
| **Multi-instance** | **Same trait, different body instances** | ✅ **left + right iris, both zones** |
| Multi-sample | Several samples of the same instance | ✅ implicitly, at enrolment (A-02) |
| **Multimodal** | **Different traits** | ✅ **iris + palm vein, vault only** |

**Level of fusion:** sensor → feature → **score** → **decision**.

> The suite uses **multi-instance** fusion; the vault uses **multi-instance nested
> inside multimodal**. Naming these correctly is worth marks, and it makes the point
> that *"fusion"* does not necessarily mean *"a second sensor"* - which is what saves
> the budget (**C-02**).

## B.2 The maths

Assuming **independent** modalities (justified in §B.8):

**Decision-level AND** - accept only if *every* matcher accepts:
```
FMR_AND  = FMR₁ × FMR₂                                  ← multiplies: security ↑↑
FNMR_AND = 1 − (1−FNMR₁)(1−FNMR₂) ≈ FNMR₁ + FNMR₂        ← adds: convenience ↓
```

**Decision-level OR** - accept if *any* matcher accepts:
```
FMR_OR  = 1 − (1−FMR₁)(1−FMR₂) ≈ FMR₁ + FMR₂             ← adds: security ↓
FNMR_OR = FNMR₁ × FNMR₂                                  ← multiplies: convenience ↑↑
```

**Score-level (sum rule)** - Gaussian equal-variance model, `d' = (μ_gen − μ_imp)/σ`:
```
simple sum,  σ₁ = σ₂ :   d'_fused = (d'₁ + d'₂)/√2        (= √2·d' when d'₁ = d'₂)
optimal weighting    :   d'_fused = √(d'₁² + d'₂²)
```
Score-level fusion is the only rule that improves **FMR and FNMR simultaneously** -
AND and OR each trade one for the other. This is the reason the suite and the vault
end up with different architectures.

**The 1:N penalty applies on top of all of the above** (from `01_Requirements`, §6):
```
FAR_system ≈ N × FMR_comparison
```

**FRR is not FNMR.** The client's "FRR ≤ 2 %" is an operational figure and must include
failure to acquire:
```
FRR = FTA + (1 − FTA) × FNMR
```
Budgeting FNMR as if it were FRR is a silent way to miss **P-EXE-02**.

## B.3 Provisional operating points

Per-comparison, 1:1, placeholder values pending C-05 verification:

| Modality (single instance) | FMR | FNMR | Note |
|---|---|---|---|
| Iris, one eye (stop-and-stare) | 1e-5 | 1.5 % | conservative commercial point |
| Iris, one eye (vault operating point) | 3e-5 | 0.78 % | relaxed from the above, see B.4 |
| Iris, one eye (on-the-move) | 1e-4 | 0.7 % | relaxed threshold, see B.5 |
| Palm vein | 1e-4 | 0.5 % | ⚠️ vendors claim far better - derated on purpose |
| Face, 3D/NIR, cooperative | 1e-4 | 2.0 % | NIST FRVT-grade algorithm |
| Fingerprint, capacitive | 1e-4 | 2.0 % | plus FTE 1–3 % |

## B.4 Vault design - iris (both eyes) AND palm vein

Operating point chosen: **per-eye FMR 3e-5**, deliberately *relaxed* from the 1e-5
commercial point. The reasoning is in B.4.1 — the second eye is spent buying back FRR,
not buying security we already have.

**Step 1 - multi-instance AND across the two eyes:**
```
FMR_iris2  = 3e-5 × 3e-5                     = 9e-10
FNMR_iris2 = 1 − (1 − 0.0078)²               = 1.554 %
```

**Step 2 - multimodal AND with palm vein:**
```
FMR_comp  = 9e-10 × 1e-4                     = 9e-14
FNMR_comp = 1 − (1 − 0.01554)(1 − 0.005)     = 2.046 %
```

**Step 3 - apply 1:N over the 4 signatories, and FTA (assume 1.0 %, two gestures):**
```
FAR_system = 4 × 9e-14                       = 3.6e-13  ✅  vs  ≤ 1e-9   (margin ≈ 2 800×)
FRR        = 0.010 + 0.990 × 0.02046         = 3.03 %   ✅  vs  ≤ 5 %    (A-03)
```

**Friction (C-01):** exactly **two contactless gestures** - look at the iris camera,
place the palm over the vein sensor. No card, no PIN, no third factor, nothing to
remember. ≈ 5 s total. This is the direct answer to the client's "Catch": the system
the client feared (3 biometric factors + dual eye scanning) is **demonstrably
unnecessary** - the margin above proves it.

### B.4.1 Why two eyes, when one eye also meets the target

A single eye **does** satisfy the requirement, and the report must say so rather than
pretend otherwise. Optimising the split of the FMR budget between the two modalities:

```
iris 1 eye @ FMR 1e-5 (FNMR 1.50 %)  ×  palm vein @ FMR 2.5e-5 (FNMR 1.26 %)
FMR_comp   = 2.5e-10
FAR_system = 4 × 2.5e-10 = 1e-9       ✅  exactly at the limit — margin 1×
FRR        = 0.010 + 0.990 × 0.0274 = 3.71 %   ✅
```

So the case for the second eye is **not feasibility — it is margin.** With one eye the
FMR budget is exhausted: buying margin costs FNMR immediately.

```
one eye, aiming for 10× margin → FMR_comp = 2.5e-11
iris 1e-5 (FNMR 1.50 %)  ×  palm vein 2.5e-6 (FNMR 4.18 %)
FRR = 0.010 + 0.990 × 0.0562 = 6.56 %   ❌  breaches A-03 (≤ 5 %)
```

| Design | FMR_comp | FAR_system | Margin | FRR | Survives 10× vendor optimism? |
|---|---|---|---|---|---|
| 1 eye, at budget | 2.5e-10 | 1e-9 | **1×** | 3.71 % ✅ | ❌ → 1e-7 |
| 1 eye, with margin | 2.5e-11 | 1e-10 | 10× | **6.56 %** ❌ | ❌ |
| 2 eyes @ 1e-5 | 1e-14 | 4e-14 | 25 000× | 4.43 % ✅ | ✅ |
| **2 eyes @ 3e-5 (chosen)** | **9e-14** | **3.6e-13** | **2 800×** | **3.03 %** ✅ | ✅ |

**With one eye you can have the FAR target or a safety margin, but not both.** The
chosen design gets both, *and* a lower FRR than the single-eye option.

A second, independent argument: the single-eye design shifts the burden onto palm vein
(forcing it to 2.5e-5, a tight point). Palm vein is the modality with the **least
independently verifiable** figures in the whole BOM — there is no NIST equivalent to
IREX or FRVT for vein patterns, only vendor claims. Making the vault's compliance
depend on the least auditable datasheet in the project is poor engineering regardless
of whether the arithmetic closes.

**Honest counter-argument:** a binocular camera costs more than a monocular one. If
quotes force the issue, monocular at the vault is legitimate *provided* independently
verified palm vein figures are obtained and zero margin is accepted explicitly — a
documented client decision, not a default.

### B.4.2 Why palm vein at all, when two eyes alone already meet the target

B.4.1 asked whether the *second eye* earns its place. It never asked the harder
question, which is the one a reviewer will actually ask, because palm vein is the
expensive component: **does the vault need a second modality at all?**

It does not — not for feasibility:

```
two eyes @ FMR 1e-5 (FNMR 1.50 %), no palm vein, one gesture (FTA 0.5 %)
FMR_comp   = 1e-5 × 1e-5                     = 1e-10
FAR_system = 4 × 1e-10                       = 4e-10   ✅  vs ≤ 1e-9  (margin 2.5×)
FNMR_comp  = 1 − (1 − 0.015)²                = 2.978 %
FRR        = 0.005 + 0.995 × 0.02978         = 3.46 %  ✅  vs ≤ 5 %
```

**Iris alone, both eyes, passes both vault requirements.** Any report that claims palm
vein is *needed* to reach 1e-9 is wrong, and we should not make that claim.

The real case for palm vein is three-fold, and only the first is arithmetic:

| | Iris only, 2 eyes @ 1e-5 | Iris 2 eyes @ 3e-5 **+ palm vein** |
|---|---|---|
| FAR_system | 4e-10 ✅ | **3.6e-13** ✅ |
| Margin vs 1e-9 | 2.5× | **2 800×** |
| FRR | 3.46 % | **3.03 %** |
| Survives ×10 vendor optimism | **❌ 4e-8** | ✅ 3.6e-10 |
| Independent attack surfaces | **1** | **2** |
| User gestures | 1 | 2 |

**1 — Robustness (C-05).** This is decisive. Iris-only has 2.5× of margin, so a single
order of magnitude of vendor optimism takes it to 4e-8 and it fails outright. The client
was burned in 2024 by exactly this; a design whose compliance evaporates at ×10 does not
answer his complaint.

**2 — Attack surface.** FAR is a statistical measure against *zero-effort* impostors. The
vault's actual threat is a **motivated attacker**, and against that threat two eyes are
not two factors: they are one sensor, one modality, one spoofing technique, one glance.
A printed iris or a patterned contact lens that defeats one eye defeats both. Adding a
**vascular** trait forces the attacker to defeat two unrelated physical processes with two
unrelated artefacts. This argument does not appear anywhere in the FAR arithmetic and is
arguably more important than it at a vault door.

**3 — FRR is not the price.** The counter-intuitive result: the multimodal design has a
*lower* FRR (3.03 %) than the iris-only design (3.46 %), despite the extra gesture.
Adding palm vein lets us relax each eye from 1e-5 to 3e-5, and the FNMR bought back by
that relaxation (1.50 % → 0.78 % per eye) exceeds the 0.5 % that palm vein costs. The
second modality is close to free in convenience terms; what it costs is **hardware and a
gesture**, not user friction.

> **Where this leaves C-01.** The honest summary for the client: the second modality buys
> robustness and attack diversity at the price of one extra contactless gesture, and costs
> nothing in rejection rate. If the BOM in Report 2 cannot afford the vein reader, the
> documented fallback is iris-only at the **tight** 1e-5 point — not at 3e-5, which fails
> without palm vein (`4 × 9e-10 = 3.6e-9` ❌). That fallback must be accompanied by an
> explicit, written client acceptance that the design no longer survives ×10.

### ❌ The naive vault design, and why it fails

The intuitive answer - *"FAR 1e-9? Use iris (1e-5) AND fingerprint (1e-4), that's
exactly 1e-9"* - **fails**:
```
FMR_comp   = 1e-5 × 1e-4 = 1e-9
FAR_system = 4 × 1e-9    = 4e-9      ❌  misses ≤ 1e-9 by 4×
```
It fails **solely because of the 1:N factor**. Include this counterexample in the
report: it is the clearest possible demonstration that §6 of the requirements was
understood.

## B.5 Suite design - iris, both eyes (multi-instance only)

The suite does **not** need a second trait. With the threshold relaxed to the
on-the-move operating point:
```
FMR_iris2  = 1e-4 × 1e-4                     = 1e-8
FNMR_iris2 = 1 − (1 − 0.007)²                = 1.395 %

FAR_system = 12 × 1e-8                       = 1.2e-7   ✅  vs  ≤ 1e-4  (margin ≈ 833×)
FRR        = 0.005 + 0.995 × 0.01395         = 1.89 %   ✅  vs  ≤ 2 %   (FTA = 0.5 %)
t          = capture ≈ 1 s + PAD + match     < 2 s      ⚠️  to be verified (B.9)
```

> ### ⚠️ The suite is not FAR-limited. It is FNMR/FTA-limited, and the margin is thin.
>
> Read the two margins side by side and the design looks unbalanced, because it is:
>
> | Quantity | Required | Designed | Headroom |
> |---|---|---|---|
> | FAR_system | ≤ 1e-4 | 1.2e-7 | **833×** |
> | FNMR per eye | ≤ **0.757 %** | 0.70 % | **1.08×** |
> | FTA (both eyes acquired) | ≤ **0.613 %** | 0.50 % | **1.23×** |
>
> The two break-even figures come straight from `FRR = FTA + (1 − FTA) · FNMR` at the
> 2 % ceiling of **P-EXE-02**:
> ```
> FTA fixed at 0.5 %  →  FNMR_comp ≤ 1.508 %  →  per-eye FNMR ≤ 0.757 %
> per-eye FNMR 0.7 %  →  FNMR_comp = 1.395 %  →  FTA        ≤ 0.613 %
> ```
> So **P-EXE-02 breaks if per-eye FNMR exceeds 0.76 %, or if FTA exceeds 0.61 %**, while
> FAR could get 833× worse before P-EXE-01 is touched. Two consequences:
>
> 1. **B.9 stress-tests the wrong variable.** Multiplying FMR by 10 is the test the design
>    passes comfortably. The test it nearly fails is a 10 % error in FNMR.
> 2. **The AND rule puts FTA on both eyes.** The suite must acquire *both* irides on the
>    move to authorise. On-the-move capture is precisely where FTA degrades, and 0.5 % for
>    a two-instance on-the-move acquisition is an optimistic placeholder, not a measured
>    figure.
>
> **Design freedom still available.** τ_suite can be relaxed from per-eye FMR 1e-4 up to
> **2.88e-4** and still survive ×10 vendor optimism:
> ```
> 12 × (10 f)² ≤ 1e-4   ⇒   f ≤ 2.88675e-4 (approximately)
> ```
> Moving down the DET curve in that window buys FNMR headroom at the cost of FAR margin we
> demonstrably do not need. We cannot quantify the gain without a real DET curve, so
> **Report 2 must pick τ_suite from measured data**, maximising FNMR headroom subject to
> `f ≤ 2.88e-4` — rather than inheriting 1e-4, which was chosen here only as a round
> placeholder.
>
> **If the measured on-the-move figures miss those two ceilings**, the escalation order is:
> (1) relax τ_suite within the window above; (2) switch to the score-level upgrade of B.6,
> which cuts FNMR ≈ 6× at identical security; (3) accept stop-and-stare hardware and
> renegotiate **P-EXE-03**. Option (3) is the one that costs the client something, which is
> why it is last.

**Matching cost is negligible:** 12 enrolled users ⇒ at most 24 iris comparisons per
transaction, microseconds. 1:N identification is computationally free at this scale -
a point worth making, since it is what allows cards to be eliminated at all.

**Note the deliberate asymmetry:** the suite runs iris at a *looser* threshold than the
vault. Same sensor family, different operating point on the DET curve, different τ per
zone. Choosing τ per zone rather than per system is the essence of the design.

### ❌ The naive suite design, and why it fails

*"FAR 1e-4 required, iris does 1e-5, done."*
```
FAR_system = 12 × 1e-5 = 1.2e-4      ❌  misses ≤ 1e-4 by 20 %
```
A single eye is **not** enough - not because the sensor is weak, but because N = 12.

## B.6 Documented upgrade path S-B - face + iris at score level

Kept as the fallback if real on-the-move iris FNMR proves worse than the placeholder
in B.3 (a real risk - see B.9).

Per-modality `d'` from the B.3 operating points, via `d' = Q⁻¹(FMR) + Q⁻¹(FNMR)`:
```
iris (1e-4 / 0.7 %)  :  d' = 3.719 + 2.457 = 6.176
face (1e-4 / 2.0 %)  :  d' = 3.719 + 2.054 = 5.773

sum rule     : d'_fused = (6.176 + 5.773)/√2 = 8.45
optimal      : d'_fused = √(6.176² + 5.773²) = 8.45      (both round to 8.45)
```
Evaluated **at the same FAR as the iris-only design** (FMR_comp = 1e-8, Q⁻¹ = 5.612):
```
FNMR_fused = Q(8.45 − 5.612) = Q(2.838) ≈ 0.23 %      vs  1.40 % for iris-only
```
⇒ roughly a **6× reduction in comparison FNMR at identical comparison FMR**. That is the
property AND and OR cannot deliver.

> ⚠️ **Honesty caveat, to be written into the report.** The equal-variance Gaussian
> model is known to be **optimistic in the tails**; real genuine/impostor score
> distributions are heavy-tailed. Treat 0.23 % as an upper bound on the benefit, not a
> specification. Report 2 must validate with real DET curves.
>
> **Procurement consequence:** score-level fusion requires an SDK that **exposes raw
> match scores**. Many vendors expose only an accept/reject decision, which would force
> the architecture down to decision level. This is a hard question to put to vendors
> *before* purchase, and belongs in the cost analysis.

## B.7 Why not a second *modality* at the suite?

> **Correction.** An earlier version of this section was titled "Why not decision-level
> fusion at the suite?" and concluded that the suite uses *score*-level fusion. That
> contradicted B.5 and the architecture: the suite **does** use decision-level fusion —
> a multi-instance AND across the two irides. What fails at the suite is decision-level
> fusion of a second **modality**, which is what this section actually shows. Score level
> is the documented *upgrade path* of B.6, not the baseline design.

Both rules fail. Using face + iris at the B.3 operating points:
```
AND :  FAR_sys = 12 × (1e-4 × 1e-4) = 1.2e-7  ✅
       FRR     = 0.005 + 0.995 × (1 − 0.993×0.98) = 3.17 %     ❌  > 2 %

OR  :  FRR     = 0.005 + 0.995 × (0.007 × 0.02)  = 0.51 %      ✅
       FAR_sys = 12 × (1e-4 + 1e-4) = 2.4e-3                   ❌  > 1e-4
```
**Neither decision rule satisfies P-EXE-01 and P-EXE-02 with a second modality.** AND
buys security the suite does not need and spends convenience it cannot afford; OR does
the reverse.

**But the same AND rule works across two instances of one modality**, which is the whole
point:

```
face + iris, AND  :  FNMR_comp = 1 − (1−0.007)(1−0.020) = 2.686 %  →  FRR 3.17 %  ❌
iris L + iris R, AND :  FNMR_comp = 1 − (1−0.007)²       = 1.395 %  →  FRR 1.89 %  ✅
```

The difference is entirely the **FNMR of the thing being added**: a second iris costs
0.7 pp, a second modality costs 2.0 pp. At the vault that extra cost is affordable
(5 % ceiling); at the suite's 2 % ceiling it is not.

So the correct formulation is: **decision-level AND at both zones — multi-instance at the
suite, multi-instance nested in multimodal at the vault.** Score level (B.6) is held in
reserve for the suite, because it is the only rule that improves FMR and FNMR *together*
and therefore the only one that helps if the measured on-the-move FNMR misses the 0.757 %
ceiling derived in B.5.

## B.8 The independence assumption

The multiplication in B.4 and B.5 is only valid for independent impostor score
distributions. Our position:

| Pair | Independent? | Argument |
|---|---|---|
| Left iris / right iris | ✅ yes | The two irides of one person are as statistically unrelated as those of two different people (Daugman). This is a **well-established** result, not an assumption we invented. |
| Iris / palm vein | ✅ yes | Different organ, different imaging physics, different feature space. No plausible shared generative factor. |
| Face / iris | ⚠️ partial | Same facial region, same capture geometry, correlated pose and cooperation failures. Safe for **FMR**; **FNMR will be correlated** (a user who turns away fails both). |

**FRR correlates even when FMR does not.** Environmental factors, user non-cooperation
and operator error cause *simultaneous* failures across modalities. The FRR figures in
B.4–B.6 are therefore mildly optimistic, while the FAR figures are sound. Report this
asymmetry rather than hiding it.

## B.9 Sensitivity analysis - what if the vendors are lying?

This is the quantified answer to **C-05**. We re-run the designs assuming every
published FMR is optimistic by a given factor:

| Vendor optimism | Vault FAR_system (≤ 1e-9) | Suite FAR_system (≤ 1e-4) |
|---|---|---|
| ×1 (as published) | 3.6e-13 ✅ (2 800× margin) | 1.2e-7 ✅ (833× margin) |
| **×10** | 3.6e-10 ✅ (2.8× margin) | 1.2e-5 ✅ (8.3× margin) |
| ×100 | 3.6e-7 ❌ | 1.2e-3 ❌ |

### B.9.1 The sensitivity that actually matters: FNMR and FTA

The table above varies the quantity the design is *least* sensitive to. Varying the
quantities it is most sensitive to tells a very different story:

| Error in the FNMR / FTA placeholders | Suite FRR (≤ 2 %) | Vault FRR (≤ 5 %) |
|---|---|---|
| as assumed | 1.89 % ✅ | 3.03 % ✅ |
| **+10 %** | **2.08 %** ❌ | 3.32 % ✅ |
| +25 % | 2.36 % ❌ | 3.77 % ✅ |
| +50 % | 2.82 % ❌ | 4.51 % ✅ |
| +100 % | 3.75 % ❌ | 5.98 % ❌ |
| **break-even** | **+6 %** | **+66 %** |

*(FNMR and FTA scaled together; vault assumes palm vein degrades with the rest.)*

**The suite fails P-EXE-02 on a 6 % error in FNMR/FTA, while surviving a 1 000 % error in
FMR.** The vault tolerates +66 %. Stating only the FMR sensitivity would therefore give
the client a badly misleading picture of where this design is fragile — the opposite of
what C-05 asks of us.

The asymmetry between the zones is itself the finding: **the vault is comfortable and the
suite is on a knife edge**, which is the reverse of the intuition that the 1e-9 zone must
be the hard one. The vault was given a 5 % FRR ceiling and three subsystems to spend it
on; the suite was given 2 % and must also acquire on the move.

Two honest aggravating factors, both already noted in B.8:
- **FNMR correlates across modalities where FMR does not.** A user who moves, blinks or
  turns away fails every subsystem at once, so the combined FNMR figures are optimistic in
  a way the FMR figures are not.
- **The AND rule compounds it.** Both zones require *every* subsystem to match, so every
  FNMR error adds; none of them cancel.

> The vault degrades by 10³ per order of vendor optimism, not 10¹, because **three**
> FMR figures are multiplied (left iris × right iris × palm vein); the suite degrades
> by 10² because only two are. This is the cost of leaning on fusion: the margin is
> real, but it is consumed three times faster than the headline numbers suggest.

**Conclusion to state in the report:** the architecture is **robust to one order of
magnitude of vendor optimism in both zones, and fails at two.** That is a far more
useful statement than quoting a single FAR, and it is exactly what the client asked
for when he said he wanted real-world performance, not lab promises.

**The dominant residual risk is not FAR - it is FNMR/FTA at the suite.** The whole
suite design rests on achieving ≈ 0.7 % FNMR per eye *on the move*. On-the-move iris
capture degrades FNMR substantially versus stop-and-stare, and true on-the-move iris
units are the single most expensive item in the BOM. If Report 2's quotes force
stop-and-stare hardware, **P-EXE-03 (t < 2 s) becomes the binding constraint**, not FAR.

---

# PART C - Summary answers

**Q1 - Modality Selection.**
Suite: **iris, both eyes**. Vault: **iris (both eyes) + palm vein**. Driven by
circumvention resistance (the biometric is the entire perimeter once cards and PINs are
gone, F-GLB-01), by NIR operation (the vault's 50 lux does not degrade the image, C-07
— though it does require pupil-dilation control, see A.3), and by low
friction (contactless, no deliberate action, C-01 and P-EXE-03). Universality and
acceptability are deliberately down-weighted: 12 known cooperative users under a Board
mandate, with supervised enrolment.

**Q2 - Fusion Architecture.**
Two different architectures, because the two zones have opposite failure costs:
- **Vault** - multi-instance AND (two eyes) nested in multimodal AND (iris + palm vein),
  at **decision level**. Delivers FAR_system = 3.6e-13 against a 1e-9 target, with
  FRR = 3.03 % and only two contactless gestures.
- **Suite** - multi-instance AND (two eyes) at a relaxed threshold, also at **decision
  level**. Delivers FAR_system = 1.2e-7 against a 1e-4 target, with FRR = 1.89 % and no
  second sensor, which is what keeps the design inside the €20,000 budget. Score-level
  face + iris is documented as the upgrade path if measured FNMR disappoints.
- Both zones therefore use decision-level AND; what differs is the *source* of the second
  opinion (a second instance at the suite, a second instance **and** a second modality at
  the vault). What B.7 rules out at the suite is a second **modality** at decision level:
  AND costs 2.0 pp of FNMR and breaks P-EXE-02, OR adds FMR and breaks P-EXE-01.
- The naive single-instance designs fail the 1:N requirement in both zones (B.4, B.5).

**Two conclusions we had to correct during review, and should state rather than bury:**
- **Palm vein is not required to reach 1e-9.** Two eyes at the tight 1e-5 point already
  give FAR_system = 4e-10. Palm vein is justified by robustness (iris-only fails at ×10
  vendor optimism), by attack-surface diversity, and because it *lowers* FRR by letting
  both eyes relax — not by feasibility (B.4.2).
- **The binding constraint is the suite's FRR, not the vault's FAR.** The suite breaks
  P-EXE-02 on a 6 % error in FNMR/FTA while tolerating a 1 000 % error in FMR; the vault
  tolerates +66 % (B.5, B.9.1). The hard zone is the convenient one.
