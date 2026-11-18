# 01 — Iris Dataset Audit

> Independent check of the iris entries in `work/datasets/README.md` (commit `15b1931`),
> against the requirements of [`00_Requirements.md`](00_Requirements.md).
> Checked on 2026-11-18 via the Kaggle API (metadata + file listing), the Zenodo API, the
> official CASIA page and, for GMBAMU, the downloaded archive.

## 1. Summary

| Dataset | Use | Why |
|---|---|---|
| **CASIA-Iris-Thousand** | **Main evaluation** | Only database large enough for R-IR-03; both eyes per subject (R-IR-05) |
| **CASIA-Iris-Lamp** | Dilation study (R-IR-09) | Lamp on/off ⇒ pupil dilation variation. **Missing from the README** |
| **CASIA-Iris-Interval** | Development / tuning | High quality, long intervals between captures; too small for the operating point |
| **GMBAMU-IRIS** | Demographic study (R-IR-11) | Age-group and gender folders; CC BY 4.0 |
| **MMU1** | Smoke tests only | Cannot resolve FMR 3e-5 at all |

## 2. Findings per dataset

### 2.1 CASIA-Iris-Thousand — Kaggle `sondosaabed/casia-iris-thousand`

- 516 MB; structure `CASIA-Iris-Thousand/<subject>/{L,R}/S5<subj>{L,R}<nn>.jpg`, 10 images
  per eye. Matches the official description: 20 000 images, 1 000 subjects, 2 000 eyes,
  IKEMB-100 dual-eye camera (IrisKing).
- Main intra-class variations: **eyeglasses and specular reflections** — relevant to R-IR-08.
- **Licence problem.** The Kaggle page declares **MIT**. The official CASIA terms say the
  database is for research and education and that **no one may distribute, publish, copy or
  disseminate it**. The uploader has no right to relicense it. We should download from the
  official page instead, and cite CASIA.
- No session information in the release; treat it as single-session (FNMR may be
  optimistic versus long-term use).

### 2.2 CASIA-Iris-Interval — Kaggle `swoyam2609/casia-iris-interval`

- 32 MB; `CASIA-Iris-Interval/<subject>/{L,R}/S1<subj>{L,R}<nn>.jpg`. 2 639 images,
  395 eyes, 320×280, close-up camera with circular NIR LED array. The official description
  gives 249 subjects, i.e. not every subject has both eyes.
- Same **licence problem** (declared MIT on Kaggle).
- Contains `Thumbs.db` files — the loader must filter by extension.
- Strength: captures separated in time, which makes FNMR less optimistic than Thousand's.

### 2.3 GMBAMU-IRIS — Zenodo record 7726601

Downloaded and inspected (162 MB, md5 `77c1ccedbd04f52863d41f1cf8a690be`).

| Check | README says | Found |
|---|---|---|
| Images | 5 501 | 5 501 JPG ✅ (Zenodo page says 5 616; the archive holds 5 501) |
| Subjects | 312 | 312 ✅ |
| Resolution | 640×480 | **Mixed**: 640×480, 480×480 and 320×240 (sample of 1 in 50) |
| L/R labelling | "separate left and right" | 2 684 L, 2 731 R, **86 images with no L/R in the name** |
| Licence | — | CC BY 4.0 ✅ |
| Sensor | — | Cross Match I SCAN 2, NIR 700–900 nm |

Other issues:
- **Inconsistent tree**: most files are `Age X-Y/<Gender>_Iris/<F|M> (k)/<L|R><n>.jpg`, but
  1 181 are one level deeper (`.../Iris/L1.jpg`). Folder name case varies (`Female_iris` vs
  `Female_Iris`). Also contains `Thumbs.db`, a `.dat` file and extension-less files.
- **One subject folder is named after a real person.** Worth one sentence in the GDPR section
  of Report 2 as an example of poor pseudonymisation in public biometric data. Do not
  reproduce the name.
- Images per subject range from 6 to 25 (most have 20).
- **Unique value:** age groups 1–10 to 71–80 and gender in the path ⇒ the only database here
  that supports R-IR-11 (C-06). Age 21–30 dominates (3 156 of 5 501 images), so the other
  groups will have wide confidence intervals.

### 2.4 MMU1 — Kaggle `naureenmohammad/mmu-iris-dataset`

- 104 MB, BMP, `MMU-Iris-Database/<k>/{left,right}/*.bmp`, 5 images per eye, 46 folders.
  Licence on Kaggle: **Unknown**. The literature describes it as LG IrisAccess 2200,
  320×240 (to confirm on the files).
- ~5e4 same-side impostor comparisons ⇒ rule-of-3 floor **6e-5**, above our 3e-5 operating
  point. **It cannot measure the quantity we need**, at any confidence level.

### 2.5 Not in the README, but needed — CASIA-Iris-Lamp

- Official CASIA-IrisV4 subset (390 MB), OKI hand-held sensor, images taken with a lamp
  switched on and off to induce pupil dilation and contraction.
- It is the direct test of the 50 lux risk at the vault (C-07, R-IR-09). It was listed in an
  earlier version of the datasets README and dropped in `15b1931`, probably because the
  "no additional authorisation" criterion was applied — but the official CASIA page offers
  direct download links.

## 3. Statistical capacity against R-IR-03

Same-side comparisons only (L vs L, R vs R), since that is how the vault matches.

| Dataset / split | Impostor comparisons | Rule-of-3 floor | Rule-of-30 floor | Resolves 3e-5? |
|---|---|---|---|---|
| Thousand, test half (500 subjects) | ~2.5e7 | 1.2e-7 | 1.2e-6 | ✅ |
| Thousand, full | ~1.0e8 | 3e-8 | 3e-7 | ✅ |
| GMBAMU, full | ~7.3e6 | 4e-7 | 4e-6 | ✅ (no dev/test split left) |
| Interval, full | ~1.7e6 | 2e-6 | 1.7e-5 | ⚠️ marginal |
| MMU1, full | ~5e4 | 6e-5 | 6e-4 | ❌ |

None of them reaches the per-comparison vault requirement (2.5e-10). That is expected: the
requirement is met by **multiplying** three subsystems, and each one only needs to be measured
at its own operating point (3e-5). Anything lower is extrapolation (00 §5).

## 4. Actions

| # | Action | Who |
|---|---|---|
| 1 | Replace the Kaggle CASIA links with the official CASIA-IrisV4 page and record the licence terms | Tiago / Miguel |
| 2 | Re-add **CASIA-Iris-Lamp** | Tiago / Miguel |
| 3 | Correct GMBAMU resolution and mention the 86 unlabelled images | Tiago / Miguel |
| 4 | Mark MMU1 as "smoke test only" | Tiago / Miguel |
| 5 | Write loaders that tolerate GMBAMU's tree and filter non-image files | Duarte |
| 6 | Outside iris scope, for Miguel: the **Tongji Contactless Palmprint** database is captured under white LED light — it is palm**print**, not palm **vein** | Miguel |
