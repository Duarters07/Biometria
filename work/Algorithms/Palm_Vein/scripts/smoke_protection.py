"""Quick checks of palm_vault.protection (seconds, no dataset needed).

    python scripts/smoke_protection.py

1. The key-derived transform is reproducible: known-answer hashes (a change would make every
   stored template unusable, so it must be deliberate).
2. perm_xor gives EXACTLY the distances of unprotected CompCode (Hamming isometry).
3. Revocation: a new key version makes old templates useless; deleting a user removes the key
   (GDPR Art. 17 crypto-shredding) without touching other users.
"""

import hashlib
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from palm_vault import protection as P  # noqa: E402
from palm_vault.algorithms.compcode import CompetitiveCode, _BITS  # noqa: E402

KNOWN = {  # sha256 prefix of the parameters for key = 32 zero bytes, 32 x 32 cells
    "perm_xor": "4fe85558ccf01cb6",
    "bloom_b2": "ceba63c109f63f05",
    "bloom_b4": "418fa649732214c7",
    "perm_xor_sub50": "9b8a020d928982a7",
    "perm_xor_fold2": "7d8261bf9d52cef3",
}


def digest(p):
    h = hashlib.sha256(p.cell_perm.tobytes() + p.bit_perm.tobytes() + p.xor_pad.tobytes()
                       + (p.fold_a.tobytes() if p.fold_a is not None else b""))
    return h.hexdigest()[:16]


def main():
    for s in P.ALL_SCHEMES:
        p = P._derive_params(bytes(32), 1024, s)
        assert digest(p) == KNOWN[s], f"{s}: transform changed ({digest(p)})"
    assert sorted(P._derive_params(bytes(32), 1024, "perm_xor").cell_perm) == list(range(1024))
    print("[OK] reproducible transform (known-answer), permutation is a bijection")

    rng = np.random.default_rng(0)

    def rand_tpl(base=None, flip=0.0):
        code = rng.integers(0, 6, (32, 32)) if base is None else base.copy()
        if base is not None:
            noisy = rng.random(code.shape) < flip
            code[noisy] = rng.integers(0, 6, noisy.sum())
        return code, {"bits": _BITS[code], "mask": np.ones((32, 32), np.uint8)}

    algo = CompetitiveCode()
    key = bytes(range(32))
    c0, t0 = rand_tpl()
    for kind, (c1, t1) in {"genuine": rand_tpl(c0, 0.2), "impostor": rand_tpl()}.items():
        raw = algo.compare(t0, t1)
        prot = P.compare_protected(t1, P.protect_template(t0, key, "perm_xor"), key)
        assert abs(raw - prot) < 1e-12, (kind, raw, prot)
    print("[OK] perm_xor distance == raw CompCode distance (genuine and impostor)")

    for scheme in ("bloom_b2", "bloom_b4"):
        st = P.protect_template(t0, key, scheme)
        d_g = P.compare_protected(rand_tpl(c0, 0.1)[1], st, key)
        d_i = P.compare_protected(rand_tpl()[1], st, key)
        d_wrong_key = P.compare_protected(rand_tpl(c0, 0.1)[1], st, bytes(32))
        assert P.compare_protected(t0, st, key) == 0.0 and d_g < d_i and d_wrong_key > d_g, (scheme, d_g, d_i)
        f = P.bloom_unprotect(st, key)
        assert (f == P.bloom_filter(P._orientation_index(t0["bits"]), P.BLOOM_BLOCK[scheme])).all()
    print("[OK] bloom schemes: self 0, genuine < impostor, wrong key worse, key + template give the filter")

    ks = P.KeyStore.create(rng_seed=7)
    k_a = ks.ensure_user("alice", "suite")
    k_b = ks.ensure_user("bob", "suite")
    assert k_a != k_b and k_a != ks.ensure_user("alice", "vault"), "keys must differ per user and zone"
    stored = P.protect_template(t0, k_a, "perm_xor")
    _, probe = rand_tpl(c0, 0.1)
    d_ok = P.compare_protected(probe, stored, k_a)
    k_new = ks.revoke("alice", "suite")
    d_old = P.compare_protected(probe, stored, k_new)
    assert d_ok < 0.3 < 0.4 < d_old, (d_ok, d_old)
    assert ks.delete_user("alice") and ks.get_key("bob", "suite") == k_b
    try:
        ks.get_key("alice", "suite")
        raise AssertionError("key of a deleted user must not be derivable")
    except KeyError:
        pass
    print(f"[OK] revocation (genuine {d_ok:.3f} -> old template with new key {d_old:.3f}); "
          "deletion removes only that user's key")


if __name__ == "__main__":
    main()
