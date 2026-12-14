# 02 - Overview: what this work does

A short, non-technical summary. For how to run it, see [03_How_To_Run](03_How_To_Run.md).

## The question

The vault opens only if the **left eye**, the **right eye** and the **palm vein** all match the person. When we designed it (Report 1), we assumed that, for each eye, an iris algorithm can reach:

- **at most 3 impostors accepted in 100 000 attempts** (FMR 3e-5), while
- **rejecting at most 1.8 legitimate users in 100** (FNMR 1.80 %).

These numbers came from papers and vendor datasheets, not from our own tests. The client explicitly asked for "real-world performance, not lab promises". This work **measures them ourselves**, with real algorithms on real iris images, and picks the best algorithm.

## What we did, in 7 steps

| Step | In plain words |
|------|----------------|
| 1. Algorithms | We took **3 existing iris algorithms** (open-iris, HDBIF, ArcIris), from three different families, and used them exactly as published. |
| 2. Images | We downloaded the **4 public iris databases** chosen by Miguel (about 27 400 infrared eye images of about 1 550 people) and cleaned them: repeated images and people registered twice were found and fixed. |
| 3. The exam | We decided which pairs of images to compare: two images of the **same eye** (the answer should be "match") and eyes of **different people** (the answer should be "no match"). About 11.5 million comparisons, identical for the 3 algorithms. |
| 4. Comparing | Each algorithm turns every image into a code and gives every pair a **distance**: small = same eye, large = different eyes. Images the algorithm cannot read count as failures, never hidden. |
| 5. Statistics | From all the distances we count, for every possible threshold, how many impostors get in and how many legitimate users are rejected. |
| 6. Choice | We pick the algorithm that **rejects the fewest legitimate users while letting in at most 3 impostors in 100 000**, and check it against the 1.8 % limit. |
| 7. Ready to use | The chosen algorithm and its threshold are packed into one simple tool, `IrisRecognizer`, that the vault only has to call. |

Before trusting step 6, we check that one algorithm (open-iris) gives on our data the **same numbers as a published paper**. If it does, our way of measuring is correct.

## Key words

| Word | Meaning |
|------|---------|
| Template | The code an algorithm extracts from an iris image. Two templates are compared, not two photos. |
| Genuine pair | Two images of the same eye of the same person. |
| Impostor pair | Eyes of two different people (same side: left with left, right with right). |
| Threshold | The distance below which the system says "match". Moving it trades security for convenience. |
| FMR (in the lectures: FAR) | Share of impostors wrongly accepted. Measures **security**. |
| FNMR (in the lectures: FRR) | Share of legitimate users wrongly rejected. Measures **convenience**. |
| EER | The point where FMR = FNMR. One number to compare algorithms. |
| DET curve | FMR against FNMR for every threshold: the full security / convenience trade-off. |
| FTA | Failure to acquire: the algorithm cannot process the image. At a door, that is a rejected user. |

## What we found

- **Chosen algorithm: ArcIris.** On CASIA-Thousand it rejects 7.44 % of legitimate users per eye while letting in about 3.7 impostors in 100 000. It never fails to read an image and takes 0.1 s per image. Details in [01_Algorithms](01_Algorithms.md#4-results-on-our-datasets).
- **No algorithm meets the 1.8 % limit.** ArcIris misses it by 5.6 points. open-iris is very accurate when it reads the eye, but fails to segment 7.7 % of the images (14 % rejections in total).
- **Our measuring is correct:** open-iris and ArcIris give the same numbers as the published paper.
- **Consequence for the vault:** with 7.44 % per eye, the vault rejects about 13 % of legitimate attempts (limit 5 %). Measured on real captures, 1 retry gives 6.5 % and 2 retries give 4.3 % (AND rule, Report 2). With score-level fusion (Report 3) the vault rejects 6.35 % in one try and **0.91 % with the 2 retries allowed**, at a vault FAR of 4.8e-10 (`work/Measurements/fusion/fusion.md`).
- **The databases had hidden problems.** CASIA-Thousand had 48 repeated images; in GMBAMU, 312 "people" are really 253 (some were copied into several folders, two of them re-encoded so only the algorithms could spot them). Left uncorrected, they distort the results.
- **HDBIF behaves worse than published**, most likely because of our setup; it was not chosen.

## What this gives the project

1. **For Report 2**: measured error rates, comparison tables and DET curves, as the course statement requires ("tests on public databases demonstrating that the architecture meets the requirements").
2. **An honest answer to the client**: either the vault design is confirmed with measured numbers, or we know exactly by how much it misses and Report 2 adjusts it.
3. **A ready-made iris component** (`IrisRecognizer`) to plug into the vault next to the palm vein.
