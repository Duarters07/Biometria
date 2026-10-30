# Requirements - Project 5: Access Control System for Executive Management & High-Security Vault

> Report 1 requires a requirements table to define the project. The purpose of this document is to address this separate section with Functional Requirements, Performance Requirements, and constraints.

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

## 6. Derived requirements (the 1:N problem)

Because of F-GLB-01 the system runs in identification mode. For N enrolled users and independent comparisons:

```
FAR_system = 1 - (1 - FAR_comparison)^N  ~=  N * FAR_comparison
```

Applying this to the client's targets:

| ID       | Zone  | N  | Required FAR_system | **Required FAR per comparison** |
|----------|-------|----|---------------------|---------------------------------|
| D-EXE-01 | Suite | 12 | <= 1e-4             | <= **8.3e-6**                   |
| D-VLT-01 | Vault | 4  | <= 1e-9             | <= **2.5e-10**                  |

**This is the single most important number in the project.** A system specified at FAR = 1e-4 per comparison and deployed 1:N over 12 users delivers a system FAR of ~= 1.2e-3 - it misses P-EXE-01 by more than an order of magnitude.

FRR is, to first order, unaffected by N (the genuine comparison either succeeds or it does not), so `FRR_system ~= FRR_comparison`.
