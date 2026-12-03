# Requirements - Project 5: Access Control System for Executive Management & High-Security Vault

> Report 1 requires a requirements table to define the project. The purpose of this document is to address this separate section with Functional Requirements, Performance Requirements, and constraints.

> **Update after Report 2 (2026-12-03).** The requirements below are unchanged. Their check against
> measured values is in Report 2, table "Requirements check" (suite: palm vein alone, vault: left iris
> AND right iris AND palm vein). Final delivery (Report 3 and presentation): 2026-12-17.

## 1. Scope

**Client**: FinCorp S.A., multinational financial institution in Lisbon. There were two invasion attempts:

- RFID card cloning;
- Social Engineering that compromised a PIN.

Two physically and operationally distinct access points, under one system:

| Zone | Location | Population | Usage profile | Environment |
|---|---|---|---|---|
| **Executive Suite** | Floor 15 | 12 C-Level board members | Continuous flow; peaks 08:00-10:00 and 17:00-19:00 | Office lighting (assumed) |
| **Vault** | Floor -2 | 4 signatories (CEO, CFO, Head of Legal, Head of Internal Audit) | 1-2 accesses per week, unpredictable times | 50 lux (dim), stable temperature |

## 2. Requirements

### 2.1 Functional Requirements 

| ID       | Zone | Requirement |
|----------|---|---|
| F-EXE-01 | Suite | The system shall grant access to floor 15 only to the 12 enrolled board members. |
| F-VLT-01 | Vault | The system shall grant access to the floor -2 vault only to the 4 enrolled signatories. |
| F-GLB-01 | Both | The system shall operate **without cards and without PINs** (explicit Board decision after the two intrusion incidents). |
| F-GLB-02 | Both | The system shall support enrolment, re-enrolment and **permanent deletion** of a subject's biometric data. |
| F-GLB-03 | Both | The system shall log every access attempt (accept/reject) for audit purposes. |
| F-GLB-04 | Both | The system shall provide a **supervised exception procedure** for legitimate users rejected by the biometric subsystem (see C-01). |

### 2.2 Performance requirements

| ID       | Zone  | Requirement       | Metric                    | Target        |
|----------|-------|-------------------|---------------------------|---------------|
| P-EXE-01 | Suite | False Accept Rate | FAR (system, 1:N)         | <= 1e-4       |
| P-EXE-02 | Suite | False Reject Rate | FRR                       | <= 2 %        |
| P-EXE-03 | Suite | Transaction time  | t                         | < 2 s         |
| P-VLT-01 | Vault | False Accept Rate | FAR (system, 1:N)         | <= 1e-9       |
| P-VLT-02 | Vault | False Reject Rate | FRR                       | not specified |
| P-VLT-03 | Vault | User friction     | nº of user actions / time | minimal       |
| P-GLB-01 | Both  | Failure to Enrol  | FTE                       | not specified |

## 3. Constraints

| ID | Constraint |
|---|---|
| **C-01** | **The "Catch".** An overly complex vault system will cause the 4 signatories to leave the vault door unlocked. Maximum security **with minimum friction for legitimate users** |
| **C-02** | **Budget: €20,000 total** (hardware + software licensing + integration) |
| **C-03** | **GDPR Art. 9**. Biometric data is a special category of personal data. Templates (fingerprint, iris, face) must not be stealable and reusable to identify the executives **in other contexts** (non-linkability). |
| **C-04** | **Right to be forgotten** (biometric data must be deletable/revocable on executive departure) |
| **C-05** | **No lab promises.** Vendor datasheet figures must be read critically and, where possible, cross-checked against independent evaluations (Driven by the 2024 incident) |
| **C-06** | **Demographic fairness.** |
| **C-07** | Vault environment is **50 lux** |

---

## 4. Assumptions

The client's memo leaves several things unstated. Where a choice had to be made, it is
recorded here rather than buried in a calculation. Each is a point a reviewer may
legitimately challenge.

| ID | Assumption | Why, and what it costs if wrong |
|---|---|---|
| **A-02** | **Enrolment is supervised.** An operator is present, multiple samples are taken, and quality is checked before a template is committed. | The population is 12 known, cooperative employees. Makes FTE manageable and exceptions immediately visible. If enrolment were unsupervised, FTE and FTA figures would both degrade. |
| **A-03** | **Vault FRR ceiling of 5 %.** The client specifies no FRR for the vault. | C-01 warns that a slow or unreliable vault gets propped open, so an unbounded FRR is not actually acceptable to him - he simply did not say so. A looser ceiling would let us buy more FAR margin; a tighter one would break the chosen operating point. |
| **A-04** | **The client's FAR targets are system (per-transaction) rates, not per-comparison rates.** So `1e-4` and `1e-9` are the probabilities that *the door wrongly opens*, and the per-comparison requirement is these divided by N (section 6). | **He never says which.** Four reasons for this reading: (1) he states FAR paired with FRR, and FRR is unambiguously per-transaction ("I cannot have the CEO locked outside"); (2) he glosses `1e-9` as "1 in a billion" and ties it to "if an unauthorized person gains entry" - an event at a door, not a template comparison; (3) in ISO/IEC 19795, FAR/FRR *are* the transaction-level rates (FMR/FNMR are the comparison-level ones), so taking his words literally is the standard-conformant reading; (4) the brief states the client is deliberately **not** a domain expert. **If wrong**, every per-comparison target is 4x (vault) / 12x (suite) stricter than it needed to be - we over-deliver. The opposite error would ship a non-compliant vault. |

> **A-01 is unassigned.** The identifier is not used anywhere in the project documents;
> the slot is left open rather than renumbering A-02/A-03, which are cited in
> `02_Modality_Matrix_and_Fusion.md`, `03_Architecture_Diagram.md` and `04_Report1_A3.md`.

---

## 6. Derived requirements (the 1:N problem)

Because of F-GLB-01 the system runs in identification mode. For N enrolled users and independent comparisons:

```
FAR_system = 1 - (1 - FAR_comparison)^N  ~=  N * FAR_comparison
```

Applying this to the client's targets, **read as system rates per A-04**:

| ID       | Zone  | N  | Required FAR_system | **Required FAR per comparison** |
|----------|-------|----|---------------------|---------------------------------|
| D-EXE-01 | Suite | 12 | <= 1e-4             | <= **8.3e-6**                   |
| D-VLT-01 | Vault | 4  | <= 1e-9             | <= **2.5e-10**                  |

**This is the single most important number in the project.** A system specified at FAR = 1e-4 per comparison and deployed 1:N over 12 users delivers a system FAR of ~= 1.2e-3 - it misses P-EXE-01 by more than an order of magnitude.

FRR is, to first order, unaffected by N (the genuine comparison either succeeds or it does not), so `FRR_system ~= FRR_comparison`.
