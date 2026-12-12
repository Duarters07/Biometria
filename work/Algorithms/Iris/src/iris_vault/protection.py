"""Cancelable templates for the ArcIris embedding (ISO/IEC 24745, GDPR Art. 9 and 17).

ArcIris gives a 512-d real vector, compared by angular distance. Three keyed transforms:

``rot``       keyed random rotation (orthogonal matrix). Preserves angles, so the matcher is
              unchanged (zero accuracy loss) and unlinkable across keys, but it is a bijection:
              with the key the embedding is recovered exactly. Counterpart of ``perm_xor`` in
              ``work/Algorithms/Palm_Vein`` (same limits, see docs/05_Template_Protection.md there).
``biohash_m`` BioHashing (Teoh et al. 2004): m keyed orthonormal projections, then the sign: an
              m-bit code compared by Hamming distance. Many-to-one (the magnitudes are dropped).
``iom_q_p``   Index-of-Max hashing (Jin et al. 2017, Gaussian random projection variant): q keyed
              Gaussian matrices W_i (p x 512); the stored value is argmax_j (W_i x)_j, an integer
              in 0..p-1; q integers in total, compared by the share of equal values.

Every random choice comes from SHAKE-256 keyed with the user's key, one stream per purpose, so a
template can be reproduced on any machine and Python version (no numpy generators involved).
"""

import hashlib
import hmac
from functools import lru_cache
from typing import Dict, Optional, Tuple

import numpy as np

DIM = 512


def derive_key(master_key: bytes, user_id: str, zone: str, salt: bytes, version: int = 1) -> bytes:
    """32-byte key of one user in one zone (same construction as the palm module)."""
    msg = f"fincorp-btp-v1|{zone}|{user_id}|rev{version}".encode("utf-8") + b"|" + salt
    return hmac.new(master_key, msg, hashlib.sha256).digest()


def _normals(key: bytes, label: str, n: int) -> np.ndarray:
    """n standard normal numbers from SHAKE-256 (Box-Muller on 53-bit uniforms)."""
    n2 = n + (n % 2)
    raw = np.frombuffer(hashlib.shake_256(b"fincorp-btp-v1|" + label.encode() + b"|" + key).digest(n2 * 8),
                        dtype="<u8")
    u = ((raw >> np.uint64(11)).astype(np.float64) + 0.5) / float(1 << 53)    # (0, 1)
    r = np.sqrt(-2.0 * np.log(u[: n2 // 2]))
    th = 2.0 * np.pi * u[n2 // 2:]
    return np.concatenate([r * np.cos(th), r * np.sin(th)])[:n]


def _orthogonal(key: bytes, label: str, rows: int, cols: int) -> np.ndarray:
    """rows x cols matrix with orthonormal rows (rows <= cols): QR of a keyed Gaussian matrix."""
    g = _normals(key, label, cols * cols if rows == cols else cols * rows).reshape(-1, cols)
    q, r = np.linalg.qr(g.T)                       # cols x rows
    q = q * np.sign(np.diag(r))[None, :]
    return q.T[:rows]


@lru_cache(maxsize=4)
def _matrix(key: bytes, scheme: str) -> np.ndarray:
    kind = scheme.split("_")[0]
    if kind == "rot":
        return _orthogonal(key, "rot", DIM, DIM)
    if kind == "biohash":
        return _orthogonal(key, "biohash", int(scheme.split("_")[1]), DIM)
    if kind == "iom":
        q, p = int(scheme.split("_")[1]), int(scheme.split("_")[2])
        return _normals(key, "iom", q * p * DIM).reshape(q, p, DIM).astype(np.float32)
    raise ValueError(f"unknown iris protection scheme '{scheme}'")


SCHEMES = ("rot", "biohash_128", "biohash_256", "iom_256_8", "iom_512_16")


def protect(vector: np.ndarray, key: bytes, scheme: str) -> np.ndarray:
    """Protected template of one embedding (what is stored)."""
    x = np.asarray(vector, dtype=np.float64)
    x = x / np.linalg.norm(x)
    m = _matrix(key, scheme)
    kind = scheme.split("_")[0]
    if kind == "rot":
        return (m @ x).astype(np.float32)
    if kind == "biohash":
        return (m @ x > 0).astype(np.uint8)
    return np.argmax(m @ x, axis=1).astype(np.uint8)         # iom: (q, p, d) @ (d,) -> (q, p)


def protect_many(vectors: np.ndarray, key: bytes, scheme: str) -> np.ndarray:
    """Same for a (n, 512) batch with one key (the probes of one claimed identity)."""
    x = np.asarray(vectors, dtype=np.float64)
    x = x / np.linalg.norm(x, axis=1, keepdims=True)
    m = _matrix(key, scheme)
    kind = scheme.split("_")[0]
    if kind == "rot":
        return (x @ m.T).astype(np.float32)
    if kind == "biohash":
        return (x @ m.T > 0).astype(np.uint8)
    q, p, _ = m.shape
    return np.argmax((x @ m.reshape(q * p, DIM).T).reshape(len(x), q, p), axis=2).astype(np.uint8)


def distance(a: np.ndarray, b: np.ndarray, scheme: str) -> np.ndarray:
    """Distance between protected templates, row by row (lower = more similar)."""
    kind = scheme.split("_")[0]
    if kind == "rot":
        cos = (a * b).sum(-1) / (np.linalg.norm(a, axis=-1) * np.linalg.norm(b, axis=-1))
        return np.arccos(np.clip(cos, -1.0, 1.0))
    return (a != b).mean(axis=-1)


def reconstruct(stored: np.ndarray, key: bytes, scheme: str) -> np.ndarray:
    """Best linear estimate of the embedding for an attacker holding the template AND the key.

    ``rot``: exact inverse. ``biohash``: back-projection of the signs. ``iom``: sum of the winning
    rows of every hash function. The result is a direction; compare it with real embeddings by
    angle. (Analysis tool, used by scripts/protection_eval_iris.py.)
    """
    m = _matrix(key, scheme)
    kind = scheme.split("_")[0]
    if kind == "rot":
        return m.T @ stored.astype(np.float64)
    if kind == "biohash":
        return m.T @ (2.0 * stored.astype(np.float64) - 1.0)
    rows = m[np.arange(m.shape[0]), stored.astype(int)]                 # (q, d)
    return rows.sum(axis=0)
