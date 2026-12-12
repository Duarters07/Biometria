"""Cancelable biometric template protection for CompCode (ISO/IEC 24745 / GDPR Art. 9 & 17).

Implements key management (zone-separated keys, per-user salts, revocation, Art. 17
crypto-shredding) and three cancelable transforms over CompCode's (H, W, 3) binary
orientation map and (H, W) validity mask:

1. ``perm_xor`` (baseline, zero accuracy loss):
   Keyed spatial cell permutation + per-cell 3-bit permutation + keyed 3-bit XOR pad.
   Because Hamming distance is invariant under both permutations and XOR, matching
   against a shifted live probe transformed in RAM reproduces unprotected CompCode
   distances identically while providing revocability and cross-zone unlinkability.
   Limitation: bijective if both the protected template and the secret key are stolen.

2. ``perm_xor_sub50`` (partly irreversible under a stolen key):
   Same keyed permutation and XOR pad, keeping only 50 % of the permuted cells
   (512 of 1024 cells = 1,536 bits). Even with the key compromised, half of the
   spatial orientation map is never stored.

3. ``perm_xor_fold2`` (many-to-one bit folding):
   Permutes and XOR-masks all 3,072 bits, then XOR-folds disjoint pairs into 1,536 bits.
   Many-to-one even when the key is known (but neighbouring cells are correlated, so this is
   not a proof of irreversibility). Measured: too inaccurate to use (docs/05_Template_Protection.md).
"""

import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Dict, Literal, Optional, Tuple

import numpy as np

from .algorithms.base import Template

Scheme = Literal["perm_xor", "bloom_b2", "bloom_b4", "perm_xor_sub50", "perm_xor_fold2"]
# Schemes of the design. The last two were tested and rejected (docs/05_Template_Protection.md);
# they stay only so that the numbers of the document can be reproduced.
SCHEMES: Tuple[Scheme, ...] = ("perm_xor", "bloom_b2", "bloom_b4")
REJECTED_SCHEMES: Tuple[Scheme, ...] = ("perm_xor_sub50", "perm_xor_fold2")
ALL_SCHEMES: Tuple[Scheme, ...] = SCHEMES + REJECTED_SCHEMES
BLOOM_BLOCK = {"bloom_b2": 2, "bloom_b4": 4}
BLOOM_WORDS = 72  # 36 horizontal + 36 vertical pairs of two orientations (6 x 6 each)

# CompCode's 3-bit code (index 0..5 -> 000, 001, 011, 111, 110, 100) back to the orientation index
_CODE_TO_IDX = np.zeros(8, dtype=np.int64)
for _code, _idx in {0: 0, 1: 1, 3: 2, 7: 3, 6: 4, 4: 5}.items():
    _CODE_TO_IDX[_code] = _idx

# All 6 permutations of 3 bits (each preserves per-cell Hamming weight and distance)
_BIT_PERMS = np.array([
    [0, 1, 2], [0, 2, 1], [1, 0, 2],
    [1, 2, 0], [2, 0, 1], [2, 1, 0],
], dtype=np.uint8)


def derive_key(master_key: bytes, user_id: str, zone: str, salt: bytes, version: int = 1) -> bytes:
    """Derive a 32-byte user+zone key via HMAC-SHA256 (domain-separated by zone and revision)."""
    msg = f"fincorp-btp-v1|{zone}|{user_id}|rev{version}".encode("utf-8") + b"|" + salt
    return hmac.new(master_key, msg, hashlib.sha256).digest()


class _KeyStream:
    """Deterministic randomness from a key: SHAKE-256 (an XOF) as a pseudo-random function.

    The key-dependent transform must be reproducible years later and on any machine, so it must
    not depend on numpy's generators (their streams may change between versions, and PCG64 is not
    a cryptographic generator). SHAKE-256 is specified by FIPS 202; each purpose of the transform
    reads its own stream (domain separation by label).
    """

    def __init__(self, key: bytes, label: str, n_bytes: int = 1 << 17):
        data = hashlib.shake_256(b"fincorp-btp-v1|" + label.encode() + b"|" + key).digest(n_bytes)
        self._words = np.frombuffer(data, dtype="<u4")
        self._pos = 0

    def below(self, n: int) -> int:
        """Uniform integer in [0, n) by rejection sampling (no modulo bias)."""
        limit = (1 << 32) // n * n
        while True:
            w = int(self._words[self._pos])
            self._pos += 1
            if w < limit:
                return w % n

    def permutation(self, n: int) -> np.ndarray:
        """Fisher-Yates shuffle of 0..n-1."""
        a = np.arange(n)
        for i in range(n - 1, 0, -1):
            j = self.below(i + 1)
            a[i], a[j] = a[j], a[i]
        return a

    def integers(self, high: int, size) -> np.ndarray:
        n = int(np.prod(size))
        return np.array([self.below(high) for _ in range(n)], dtype=np.uint8).reshape(size)


@dataclass
class _CompCodeParams:
    """Deterministic transformation parameters derived from a 32-byte key."""

    cell_perm: np.ndarray      # (N_keep,) indices into flattened H*W grid
    bit_perm: np.ndarray       # (N_keep, 3) column indices in {0, 1, 2}
    xor_pad: np.ndarray        # (N_keep, 3) uint8 in {0, 1}
    fold_a: Optional[np.ndarray] = None  # (M,) flat bit indices for fold2
    fold_b: Optional[np.ndarray] = None  # (M,) flat bit indices for fold2
    fold_xor: Optional[np.ndarray] = None


@lru_cache(maxsize=512)
def _derive_params(key: bytes, n_cells: int, scheme: Scheme) -> _CompCodeParams:
    if scheme not in ALL_SCHEMES:
        raise ValueError(f"Unknown protection scheme '{scheme}'. Expected one of {ALL_SCHEMES}")
    if scheme in BLOOM_BLOCK:
        nb = int(round(n_cells ** 0.5)) // BLOOM_BLOCK[scheme]
        n_bits = nb * nb * BLOOM_WORDS
        return _CompCodeParams(cell_perm=_KeyStream(key, "bloomperm").permutation(n_bits),
                               bit_perm=np.zeros((0, 3), dtype=np.uint8),
                               xor_pad=_KeyStream(key, "bloompad").integers(2, (n_bits,)))
    perm = _KeyStream(key, "cells").permutation(n_cells)
    if scheme == "perm_xor_sub50":
        perm = perm[: n_cells // 2]
    k_cells = len(perm)
    bit_perm = _BIT_PERMS[_KeyStream(key, "bitperm").integers(6, (k_cells,))]
    xor_pad = _KeyStream(key, "pad").integers(2, (k_cells, 3))
    if scheme != "perm_xor_fold2":
        return _CompCodeParams(cell_perm=perm, bit_perm=bit_perm, xor_pad=xor_pad)

    total_bits = k_cells * 3
    bit_order = _KeyStream(key, "fold").permutation(total_bits)
    half = total_bits // 2
    fold_xor = _KeyStream(key, "foldxor").integers(2, (half,))
    return _CompCodeParams(
        cell_perm=perm,
        bit_perm=bit_perm,
        xor_pad=xor_pad,
        fold_a=bit_order[:half],
        fold_b=bit_order[half : 2 * half],
        fold_xor=fold_xor,
    )


def _orientation_index(bits: np.ndarray) -> np.ndarray:
    b = np.asarray(bits, dtype=np.int64)
    return _CODE_TO_IDX[b[..., 0] * 4 + b[..., 1] * 2 + b[..., 2]]


def bloom_filter(orient: np.ndarray, block: int) -> np.ndarray:
    """Block-wise set of orientation pairs (a Bloom filter with one hash: the word itself).

    ``orient`` is the (H, W) orientation index map (0..5). For each ``block`` x ``block`` group of
    cells, bit w is set when some pair of horizontally (w < 36) or vertically (w >= 36) adjacent
    cells inside the block has the orientation pair w. Positions inside the block are lost: this is
    the many-to-one step (after Rathgeb et al.'s Bloom-filter templates for iris codes).
    """
    h, w = orient.shape
    nb_y, nb_x = h // block, w // block
    f = np.zeros((nb_y, nb_x, BLOOM_WORDS), dtype=bool)
    ys, xs = np.mgrid[0:h, 0:w]
    sel = (xs[:, :-1] % block) != block - 1                      # horizontal pair inside a block
    f[(ys[:, :-1] // block)[sel], (xs[:, :-1] // block)[sel],
      (6 * orient[:, :-1] + orient[:, 1:])[sel]] = True
    sel = (ys[:-1, :] % block) != block - 1                      # vertical pair inside a block
    f[(ys[:-1, :] // block)[sel], (xs[:-1, :] // block)[sel],
      (36 + 6 * orient[:-1, :] + orient[1:, :])[sel]] = True
    return f.reshape(-1)


def bloom_unprotect(template: Template, key: bytes) -> np.ndarray:
    """The Bloom filter an attacker recovers from a protected bloom template when he has the key."""
    scheme = str(template["scheme"])
    h, w = (int(x) for x in template["shape"])
    params = _derive_params(key, h * w, scheme)  # type: ignore[arg-type]
    x = np.asarray(template["bits"], dtype=np.uint8) ^ params.xor_pad
    f = np.empty_like(x)
    f[params.cell_perm] = x
    return f.astype(bool)


def _apply_to_flat(bits_flat: np.ndarray, mask_flat: np.ndarray, params: _CompCodeParams,
                   scheme: Scheme) -> Tuple[np.ndarray, np.ndarray]:
    """Transform flattened (H*W, 3) bits and (H*W,) mask using pre-derived params."""
    sel_bits = bits_flat[params.cell_perm]
    rows = np.arange(len(params.cell_perm))[:, None]
    permuted = sel_bits[rows, params.bit_perm] ^ params.xor_pad
    sel_mask = mask_flat[params.cell_perm].astype(bool)

    if scheme != "perm_xor_fold2":
        return permuted.astype(np.uint8), sel_mask.astype(np.uint8)

    # Many-to-one 2-to-1 XOR folding: bit valid iff BOTH paired source cells are valid
    cell_mask_bits = np.repeat(sel_mask, 3)
    flat_b = permuted.reshape(-1)
    folded_bits = (flat_b[params.fold_a] ^ flat_b[params.fold_b] ^ params.fold_xor).astype(np.uint8)
    folded_mask = (cell_mask_bits[params.fold_a] & cell_mask_bits[params.fold_b]).astype(np.uint8)
    return folded_bits, folded_mask


def protect_template(template: Template, key: bytes, scheme: Scheme = "perm_xor") -> Template:
    """Apply a cancelable transform to a raw CompCode template (no key stored inside)."""
    bits = np.asarray(template["bits"], dtype=np.uint8)
    mask = np.asarray(template["mask"], dtype=np.uint8)
    h, w, c = bits.shape
    if c != 3:
        raise ValueError(f"Expected CompCode bits shape (H, W, 3), got {bits.shape}")
    params = _derive_params(key, h * w, scheme)
    if scheme in BLOOM_BLOCK:
        f = bloom_filter(_orientation_index(bits), BLOOM_BLOCK[scheme]).astype(np.uint8)
        return {"bits": (f[params.cell_perm] ^ params.xor_pad).astype(np.uint8),
                "mask": np.ones(len(f), dtype=np.uint8),
                "shape": np.array([h, w], dtype=np.int32), "scheme": np.array(scheme)}
    p_bits, p_mask = _apply_to_flat(bits.reshape(h * w, 3), mask.reshape(h * w), params, scheme)
    return {
        "bits": p_bits,
        "mask": p_mask,
        "shape": np.array([h, w], dtype=np.int32),
        "scheme": np.array(scheme),
    }


def _shifted_grids(bits: np.ndarray, mask: np.ndarray, shift: int):
    """Yield flattened (bits, mask) for all (2*shift+1)^2 spatial translations of a raw probe."""
    h, w, _ = bits.shape
    n_cells = h * w
    for dy in range(-shift, shift + 1):
        r_src = slice(max(0, -dy), h + min(0, -dy))
        r_dst = slice(max(0, dy), h + min(0, dy))
        for dx in range(-shift, shift + 1):
            c_src = slice(max(0, -dx), w + min(0, -dx))
            c_dst = slice(max(0, dx), w + min(0, dx))
            sb = np.zeros((h, w, 3), dtype=np.uint8)
            sm = np.zeros((h, w), dtype=bool)
            sb[r_dst, c_dst] = bits[r_src, c_src]
            sm[r_dst, c_dst] = mask[r_src, c_src]
            yield sb.reshape(n_cells, 3), sm.reshape(n_cells)


def compare_protected(probe_raw: Template, enrolled_prot: Template, key: bytes,
                      shift: int = 4, min_overlap: float = 0.5) -> float:
    """Compare a raw live probe (shifted in RAM) against a stored protected CompCode template.

    Never unprotects ``enrolled_prot``. Each shifted probe is transformed in memory using
    ``key`` and compared by normalized Hamming distance in the protected domain.
    """
    scheme = str(enrolled_prot["scheme"])
    h, w = (int(x) for x in enrolled_prot["shape"])
    params = _derive_params(key, h * w, scheme)  # type: ignore[arg-type]

    if scheme in BLOOM_BLOCK:
        # blocks tolerate small shifts by themselves: search +-2 cells (np.roll), not +-4
        orient = _orientation_index(probe_raw["bits"])
        stored = np.asarray(enrolled_prot["bits"], dtype=np.uint8)
        best = np.inf
        for dy in range(-min(shift, 2), min(shift, 2) + 1):
            for dx in range(-min(shift, 2), min(shift, 2) + 1):
                f = bloom_filter(np.roll(orient, (dy, dx), (0, 1)), BLOOM_BLOCK[scheme]).astype(np.uint8)
                best = min(best, float(((f[params.cell_perm] ^ params.xor_pad) != stored).mean()))
        return best

    eb = enrolled_prot["bits"].astype(bool)
    em = enrolled_prot["mask"].astype(bool)
    need = min_overlap * len(em)

    pb_raw = np.asarray(probe_raw["bits"], dtype=np.uint8)
    pm_raw = np.asarray(probe_raw["mask"], dtype=bool)

    best = np.inf
    for sb_flat, sm_flat in _shifted_grids(pb_raw, pm_raw, shift):
        pb, pm = _apply_to_flat(sb_flat, sm_flat, params, scheme)  # type: ignore[arg-type]
        valid = em & pm.astype(bool)
        n = int(valid.sum())
        if n < need:
            continue
        if scheme == "perm_xor_fold2":
            d = float((pb.astype(bool)[valid] != eb[valid]).sum()) / float(n)
        else:
            diff = (pb.astype(bool) != eb).sum(axis=-1)
            d = float(diff[valid].sum()) / (3.0 * n)
        if d < best:
            best = d
    return best if np.isfinite(best) else float("nan")


def compare_cross_protected(prot_a: Template, prot_b: Template, min_overlap: float = 0.5) -> float:
    """Direct comparison between two stored protected templates without keys (unlinkability test)."""
    ba, bb = prot_a["bits"].astype(bool), prot_b["bits"].astype(bool)
    ma, mb = prot_a["mask"].astype(bool), prot_b["mask"].astype(bool)
    if ba.shape != bb.shape or ma.shape != mb.shape:
        return float("nan")
    valid = ma & mb
    n = int(valid.sum())
    if n < min_overlap * len(ma):
        return float("nan")
    if ba.ndim == 1:
        return float((ba[valid] != bb[valid]).sum()) / float(n)
    diff = (ba != bb).sum(axis=-1)
    return float(diff[valid].sum()) / (3.0 * n)


def invert_template(template: Template, key: bytes) -> Tuple[np.ndarray, np.ndarray]:
    """What an attacker holding the protected template AND the key can recover (analysis tool).

    Returns ``(bits, known)``: ``bits`` is the (H, W, 3) orientation map with the stored cells put
    back in place, and ``known`` the (H, W) mask of cells that were recovered exactly. For
    ``perm_xor`` every cell is known (the transform is a bijection); ``perm_xor_sub50`` recovers
    only the stored half; the folded scheme cannot be inverted this way.
    """
    scheme = str(template["scheme"])
    if scheme == "perm_xor_fold2":
        raise ValueError("perm_xor_fold2 is many-to-one: no exact cell-wise inverse")
    h, w = (int(x) for x in template["shape"])
    params = _derive_params(key, h * w, scheme)  # type: ignore[arg-type]
    x = np.asarray(template["bits"], dtype=np.uint8) ^ params.xor_pad
    sel = np.empty_like(x)
    rows = np.arange(len(x))[:, None]
    sel[rows, params.bit_perm] = x                      # undo the 3-bit permutation of each cell
    full = np.zeros((h * w, 3), dtype=np.uint8)
    known = np.zeros(h * w, dtype=bool)
    full[params.cell_perm] = sel                        # undo the cell permutation
    known[params.cell_perm] = True
    return full.reshape(h, w, 3), known.reshape(h, w)


@dataclass
class KeyStore:
    """Zone-separated key store supporting revocation and GDPR Art. 17 deletion."""

    master_keys: Dict[str, bytes] = field(default_factory=dict)
    users: Dict[str, Dict[str, dict]] = field(default_factory=dict)

    @classmethod
    def create(cls, zones: Tuple[str, ...] = ("suite", "vault"),
               rng_seed: Optional[int] = None) -> "KeyStore":
        if rng_seed is None:
            masters = {z: os.urandom(32) for z in zones}
        else:
            rng = np.random.default_rng(rng_seed)
            masters = {z: rng.bytes(32) for z in zones}
        return cls(master_keys=masters, users={})

    def ensure_user(self, user_id: str, zone: str) -> bytes:
        if zone not in self.master_keys:
            raise KeyError(f"Unknown zone '{zone}'")
        zmap = self.users.setdefault(user_id, {})
        if zone not in zmap:
            zmap[zone] = {"salt": os.urandom(16).hex(), "version": 1}
        rec = zmap[zone]
        return derive_key(self.master_keys[zone], user_id, zone, bytes.fromhex(rec["salt"]), rec["version"])

    def get_key(self, user_id: str, zone: str) -> bytes:
        if zone not in self.master_keys:
            raise KeyError(f"Unknown zone '{zone}'")
        rec = self.users.get(user_id, {}).get(zone)
        if rec is None:
            raise KeyError(f"No enrolled key for user '{user_id}' in zone '{zone}'")
        return derive_key(self.master_keys[zone], user_id, zone, bytes.fromhex(rec["salt"]), rec["version"])

    def revoke(self, user_id: str, zone: str) -> bytes:
        """Rotate salt and increment version so all prior templates in `zone` become unusable."""
        if zone not in self.master_keys:
            raise KeyError(f"Unknown zone '{zone}'")
        zmap = self.users.setdefault(user_id, {})
        prev_ver = zmap.get(zone, {}).get("version", 0)
        zmap[zone] = {"salt": os.urandom(16).hex(), "version": prev_ver + 1}
        return self.get_key(user_id, zone)

    def delete_user(self, user_id: str) -> bool:
        """GDPR Art. 17 crypto-shredding: drop all zone salts for `user_id`."""
        return self.users.pop(user_id, None) is not None

    def save(self, path: Path) -> None:
        payload = {
            "master_keys": {z: k.hex() for z, k in self.master_keys.items()},
            "users": self.users,
        }
        Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "KeyStore":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            master_keys={z: bytes.fromhex(h) for z, h in payload["master_keys"].items()},
            users=payload["users"],
        )
