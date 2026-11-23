"""Phase 3: build the pair lists of every dataset (same pairs for every algorithm).

Inputs:  results/manifests/<dataset>.csv (Phase 2), configs/protocol.yaml
Outputs:
    protocols/pairs.sha256               content hash of every pair file (committed)
    results/pairs/<dataset>_<split>.npz  pair lists (git-ignored, regenerated identically)
    results/pairs/<dataset>_split.csv    person -> split (git-ignored, for inspection)

Checks (exit code 1 if any fails): no person in two splits; genuine count = closed form;
exhaustive impostor count = closed form; impostors never the same person or hand side;
hash equal to the recorded one when it exists (same pairs as the rest of the group).

Usage (from work/Algorithms/Palm_Vein/):
    python scripts/make_pairs.py
    python scripts/make_pairs.py --only mmu_palm
"""

import argparse
import sys

import numpy as np
import pandas as pd

from palm_vault.paths import ROOT, RESULTS
from palm_vault.protocol.pairs import build_pairs, expected_counts, load_protocol, split_persons

PROTOCOLS = ROOT / "protocols"
HASHES = PROTOCOLS / "pairs.sha256"


def read_hashes() -> dict:
    if not HASHES.exists():
        return {}
    return {name: h for h, name in (l.split() for l in HASHES.read_text().splitlines() if l.strip())}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="dataset key")
    args = ap.parse_args()

    protocol = load_protocol()
    seed = protocol["seed"]
    hashes = read_hashes()
    (RESULTS / "pairs").mkdir(parents=True, exist_ok=True)
    PROTOCOLS.mkdir(exist_ok=True)
    all_ok = True

    for key, spec in protocol["datasets"].items():
        if args.only and key != args.only:
            continue
        manifest_path = RESULTS / "manifests" / f"{key}.csv"
        if not manifest_path.exists():
            sys.exit(f"{manifest_path} missing. Run: python scripts/build_manifest.py")
        m = pd.read_csv(manifest_path, dtype=str, keep_default_na=False)

        assignment = split_persons(m["subject"], spec["split"], seed)
        m["split"] = m["subject"].map(assignment)
        pd.DataFrame(sorted(assignment.items()), columns=["subject", "split"]).to_csv(
            RESULTS / "pairs" / f"{key}_split.csv", index=False)

        print(f"\n[{key}]")
        for split, part in m.groupby("split"):
            pairs = build_pairs(part, key, split, spec["impostors"], seed, spec.get("impostor_sides", "same"),
                                spec.get("genuine_sessions", "any"))
            name = f"{key}_{split}.npz"
            pairs.save(RESULTS / "pairs" / name)

            exp = expected_counts(part, spec.get("impostor_sides", "same"), spec.get("genuine_sessions", "any"))
            ids = pairs.image_ids
            idx = part.set_index("image_id").loc[ids]
            imp = ~pairs.genuine
            checks = {
                "genuine = closed form": pairs.n_genuine == exp["genuine"],
                "impostors = closed form" if spec["impostors"] == "all" else "impostors = requested sample":
                    pairs.n_impostor == (exp["impostor_all"] if spec["impostors"] == "all" else int(spec["impostors"])),
                "impostors: different person": bool(np.all(idx["subject"].to_numpy()[pairs.i[imp]] != idx["subject"].to_numpy()[pairs.j[imp]])),
                "impostors: same hand side (if required)": spec.get("impostor_sides", "same") == "any" or bool(np.all(idx["hand"].to_numpy()[pairs.i[imp]] == idx["hand"].to_numpy()[pairs.j[imp]])),
                "no duplicate pairs": len(np.unique(np.stack([pairs.i, pairs.j], 1), axis=0)) == len(pairs.i),
            }
            digest = pairs.content_hash()
            if name in hashes:
                checks["same pairs as recorded (protocols/pairs.sha256)"] = hashes[name] == digest
            hashes[name] = digest
            ok = all(checks.values())
            all_ok &= ok
            print(f"  [{'OK' if ok else 'FAIL'}] {split:<4} persons {part['subject'].nunique():>4}  images {len(part):>6}  "
                  f"genuine {pairs.n_genuine:>9,}  impostor {pairs.n_impostor:>11,}"
                  + ("" if spec["impostors"] == "all" else f"  (of {exp['impostor_all']:,} possible)"))
            for c, v in checks.items():
                if not v:
                    print(f"      check failed: {c}")

        overlap = m.groupby("subject")["split"].nunique().max() > 1
        if overlap:
            all_ok = False
            print("  check failed: a person is in two splits")

    HASHES.write_text("".join(f"{h}  {n}\n" for n, h in sorted(hashes.items())))
    print(f"\nPair files in {RESULTS / 'pairs'}; hashes in {HASHES.relative_to(ROOT)}")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
