# 03 - Score Format (iris and palm vein)

The vault accepts only if left iris AND right iris AND palm vein all match. To evaluate that rule with shared code, both comparators must write their comparison scores in the same format. This is the proposal to agree with Diogo.

## One CSV per run

`results/scores/<dataset>_<algorithm>_<split>.csv`

| Column            | Type   | Example            | Meaning                                                              |
|-------------------|--------|--------------------|----------------------------------------------------------------------|
| `probe_id`        | string | `thousand/123/L/04`| Image used as probe                                                  |
| `gallery_id`      | string | `thousand/087/L/00`| Enrolled image (or template) it was compared against                 |
| `subject_probe`   | string | `thousand/123`     | Subject of the probe                                                 |
| `subject_gallery` | string | `thousand/087`     | Subject of the gallery image                                         |
| `instance`        | string | `iris_L`           | One of `iris_L`, `iris_R`, `palm_L`, `palm_R`                        |
| `genuine`         | 0 / 1  | `0`                | 1 if same subject and same instance                                  |
| `status`          | string | `ok`               | `ok`, or `fta` if either image failed to process                     |
| `score`           | float  | `0.4612`           | Comparison score; empty when `status` is `fta`                       |

Rules:

- **Failures are rows, not omissions.** A pair whose probe or gallery failed is written with `status = fta` and an empty score. The evaluation then reports results both ignoring failures and counting them as rejections.
- **IDs are prefixed with the dataset**, so iris and palm vein files never collide.
- **Only same-instance comparisons** (left iris vs left iris, never left vs right).

## One YAML next to each CSV

`results/scores/<same name>.yaml`

```yaml
dataset: casia_thousand
algorithm: open-iris 1.11.2
split: test
score_type: dissimilarity     # dissimilarity (lower = more similar) or similarity
commit: <git hash of the code that produced the file>
config: configs/<file>.yaml
date: 2026-11-18
```

`score_type` matters: iris gives Hamming distances (dissimilarity), palm vein may give similarities. The shared evaluation code reads it and flips the sign where needed, so nobody has to remember.

## Open points with Diogo

- Does the palm vein comparator produce one score per pair, like iris?
- Palm vein and iris databases have different subjects. For the vault rule we will need **chimeric subjects** (pair iris subject k with palm subject k at random). Agree on how and with which seed.
