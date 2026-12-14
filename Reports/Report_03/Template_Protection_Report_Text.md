# Report text: template protection (proposal for Section 2.2, 2.3, 5 and the BOM)

Proposed wording, in English like the report. It does **not** edit `Reports/Report_02`; whoever
owns the report decides what to paste. Evidence: `Palm_Vein/docs/05_Template_Protection.md` and
`Iris/docs/04_Template_Protection.md`. Numbers marked (P) are PolyU NIR (palm), (G) GMBAMU (iris),
public datasets, thresholds from the same sample, so they compare schemes with each other and
are not the operating figures of the suite and the vault.

## 2.2 Security: PAD and template protection (template-protection part)

**Approach.** No raw template is stored. Each person's CompCode map and ArcIris embedding are
stored only after a keyed, repeatable transform (cancelable biometrics, ISO/IEC 24745). The key
of one person in one zone is `HMAC-SHA256(master key of the zone, zone | person | revision | salt)`:
the suite key and the vault key of the same person differ, revoking one person means a new
revision and re-enrolment of that person only, and deleting a person (GDPR Art. 17) means
discarding the salt so the key cannot be derived again. This replaces "one key per zone", which
would force re-enrolling everybody on every revocation.

**Transforms.** Palm: keyed permutation of the 32 x 32 cells, of the 3 bits inside each cell, and
a keyed XOR pad. Because it is an isometry for the Hamming distance, the score equals the
unprotected one (P: EER 0.09 %, FNMR 0.26 % at FMR 1e-4, both with and without the transform).
The probe is shifted (+-4 cells) before it is transformed with the claimed identity's key.
Iris: keyed orthogonal rotation of the 512-d embedding, again with identical scores (G: EER
0.63 %, FNMR 0.93 % at FMR 1e-4).

**Measured properties.** (i) *Revocability:* an old template compared with the same person's
probe under a new key matches no more than an unrelated pair (0.00 % at FMR 1e-3, 3 000 pairs).
(ii) *Unlinkability:* the global measure D_sys (Gomez-Barrero et al.) between the suite and the
vault databases is 0.026 for the palm and 0.025 for the iris, at the noise floor (0.025-0.029)
obtained with shuffled labels; for unprotected templates it is 0.999 and 0.992.

**What the transform does not do.** If the attacker holds the key *and* the stored template, he
inverts it: the injected reconstruction is accepted 99.7 % (palm, FMR 1e-4) and 98.9 % (iris)
of the time. We tested the obvious ways of making the transform irreversible, and report them:
dropping half of the cells (`sub50`) still gave 99.1 %, because orientation fields are smooth;
folding bits gave an EER of 4 %. A keyed block-Bloom-filter variant (Rathgeb et al.) lowered the
accepted rate to 33 % (2 x 2 blocks) and 19.5 % (4 x 4), but raised FNMR at FMR 1e-4 from 0.26 %
to 0.57 % and 2.07 %; keyed BioHashing on the iris reached 41 % at 5.2 % FNMR. None of these is
presented as safe: we only claim that the transform protects a leaked database, and that
stronger variants buy part of the key-theft case at a cost in accuracy.

**Therefore the architecture around the transform carries the remaining risk:**

1. **HSM.** The zone master keys live in a hardware security module that derives the user key
   inside; the database holds no key. The module is a new item in the BOM (one unit plus a
   second for availability).
2. **Matching on the server.** The Rakinda RD920 is used only to capture; its on-board
   matcher is disabled because it would bypass the transform. CompCode and ArcIris run in a
   trusted server component, which asks the HSM for the user key, shifts and transforms the
   probe and compares in the protected domain. Cost at the door: about 2 ms per palm comparison
   (81 shifts, one core), so 12 people stay far below the 2 s limit.
3. **Authenticated channel and liveness.** Reader to server over mutual TLS with reader
   identity, so a reconstructed code cannot be injected from outside; PAD at the sensor
   (Section 2.2, PAD part).
4. **Encryption at rest.** The template database is encrypted with a storage key that is not the
   transform key.
5. **Revocation procedure.** Suspected leak: new revision of the affected users, re-enrolment,
   old record deleted.

If an attacker controls the matching server and the HSM, no template transform helps; this is
stated in Section 5.

## 2.3 Privacy (one sentence to add)

Only transformed representations are stored, never the raw template, in line with Lei 58/2019
Art. 28 no. 6 (*to be checked against the consolidated text in Diário da República before it
is cited*); erasure under Art. 17 is done by discarding the person's salt.

## 5 Limitations (rows to add)

| Limitation | Effect |
|---|---|
| Key and template stolen together | The transform alone is broken (99.7 % palm, 98.9 % iris); the HSM, server matching and authenticated channel carry the protection. |
| Evaluated on public ROI datasets | Cost on RD920 free-pose frames not measured; the transform is an isometry, so none is expected, but it is a consequence, not a measurement. |
| One attack model per scheme (simple reconstruction / hill climbing) | The Bloom and BioHashing figures are upper bounds on safety, not proofs. |
| Prototype key store writes keys in clear text | Demo only; production uses the HSM. |

## BOM line

HSM (or secure element) for the zone master keys, one primary and one spare. To be priced by
the group; not priced here.

## Consistency to check in files we did not edit

Done (2026-12-14): `03_Architecture_Diagram.md` shows per-person, per-zone keys, the HSM and
matching on the server; `02_*` has an update note. Still to check: the architecture figure of
Report 2 (`figures/architecture.tex`, "one key per zone") if it is reused in Report 3.

## For the author to verify before submitting

- The text of Lei 58/2019 Art. 28 no. 6 (only law-firm summaries were read).
- The D_sys equations in Gomez-Barrero et al. (the definition was checked against the preprint
  abstract and summaries, not re-derived).
- PAD is not covered here: it needs physical captures with the RD920 (printed and screen palm).
