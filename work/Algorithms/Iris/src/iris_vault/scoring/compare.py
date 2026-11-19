"""Phase 4b: compare every pair of a split with one algorithm.

Input:  results/pairs/<dataset>_<split>.npz (Phase 3) and the templates of Phase 4a.
Output: results/scores/<algorithm>/<dataset>_<split>.npz (git-ignored)

    score     (p,) float32  comparison score; NaN when the pair could not be compared
    status    (p,) uint8    0 = ok, 1 = an image failed extraction (FTA), 2 = comparison failed
    genuine   (p,) bool     copied from the pair file
    i, j      (p,) int32    copied from the pair file (indices into image_ids)
    image_ids (n,) str      copied from the pair file
    + metadata: algorithm, dataset, split, score_type, pairs_hash

Pairs with a failed image are kept (status 1), never dropped: the statistics report results
both ignoring failures and counting them as rejections.

Templates are loaded once in the parent process; workers are forked and read them through
copy-on-write memory, each scoring a chunk of pairs.
"""

import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from tqdm import tqdm

from ..paths import RESULTS
from ..protocol.pairs import Pairs
from .extract import log_path, template_dir

OK, FTA, COMPARE_FAILED = 0, 1, 2
_STATE = {}


def scores_path(algorithm: str, dataset: str, split: str) -> Path:
    return RESULTS / "scores" / algorithm / f"{dataset}_{split}.npz"


def _score_chunk(bounds):
    lo, hi = bounds
    algo, templates, i, j = _STATE["algo"], _STATE["templates"], _STATE["i"], _STATE["j"]
    score = np.full(hi - lo, np.nan, dtype=np.float32)
    status = np.zeros(hi - lo, dtype=np.uint8)
    for k in range(lo, hi):
        a, b = templates[i[k]], templates[j[k]]
        if a is None or b is None:
            status[k - lo] = FTA
            continue
        s = algo.compare(a, b)
        if np.isfinite(s):
            score[k - lo] = s
        else:
            status[k - lo] = COMPARE_FAILED
    return lo, score, status


def score_split(algorithm: str, dataset: str, split: str, workers: int = 14, chunk: int = 5000) -> Path:
    from ..algorithms.registry import get_algorithm
    from ..runtime import limit_threads

    pairs = Pairs.load(RESULTS / "pairs" / f"{dataset}_{split}.npz", dataset, split)
    manifest = pd.read_csv(RESULTS / "manifests" / f"{dataset}.csv", dtype=str, keep_default_na=False)
    md5 = manifest.set_index("image_id").loc[pairs.image_ids, "md5"].to_numpy()
    log = pd.read_csv(log_path(algorithm, dataset), dtype=str, keep_default_na=False).set_index("image_id")
    missing = [k for k in pairs.image_ids if k not in log.index]
    if missing:
        raise RuntimeError(f"{len(missing)} images of {dataset}/{split} not extracted yet with {algorithm}")

    tdir = template_dir(algorithm, dataset)
    templates = []
    for image_id, h in tqdm(zip(pairs.image_ids, md5), total=len(md5), desc=f"load {algorithm}/{dataset}_{split}", unit="tpl"):
        if log.at[image_id, "status"] == "ok":
            with np.load(tdir / f"{h}.npz", allow_pickle=False) as z:
                templates.append({k: z[k] for k in z.files})
        else:
            templates.append(None)

    limit_threads(1)
    algo = get_algorithm(algorithm)
    _STATE.update(algo=algo, templates=templates, i=pairs.i, j=pairs.j)

    n = len(pairs.i)
    score = np.full(n, np.nan, dtype=np.float32)
    status = np.zeros(n, dtype=np.uint8)
    chunks = [(lo, min(lo + chunk, n)) for lo in range(0, n, chunk)]
    # fork: workers inherit the templates already in memory. ProcessPoolExecutor raises if a
    # worker dies, instead of hanging.
    with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork")) as pool, \
            tqdm(total=n, desc=f"score {algorithm}/{dataset}_{split}", unit="pair") as bar:
        for lo, s, st in pool.map(_score_chunk, chunks):
            score[lo:lo + len(s)] = s
            status[lo:lo + len(st)] = st
            bar.update(len(s))
    _STATE.clear()

    out = scores_path(algorithm, dataset, split)
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, score=score, status=status, genuine=pairs.genuine, i=pairs.i, j=pairs.j,
                        image_ids=pairs.image_ids, algorithm=algorithm, dataset=dataset, split=split,
                        score_type=algo.score_type, pairs_hash=pairs.content_hash())
    return out


def sanity(path: Path) -> dict:
    """Phase 4 check: FTA, separation of genuine and impostor scores, suspicious impostors.

    Suspicious = impostor pair scoring better than the median genuine pair: for a working
    algorithm this should essentially never happen, so it points at hidden duplicates
    (re-encoded copies) or labelling errors in the dataset.
    """
    z = np.load(path, allow_pickle=False)
    score, status, genuine = z["score"], z["status"], z["genuine"]
    sign = 1.0 if str(z["score_type"]) == "distance" else -1.0  # make lower = more similar
    ok = status == OK
    g, imp = sign * score[ok & genuine], sign * score[ok & ~genuine]
    g_med = float(np.median(g)) if len(g) else float("nan")
    suspicious = np.flatnonzero(ok & ~genuine & (sign * score <= g_med))
    return {
        "pairs": len(score),
        "fta pairs %": round(100 * float(np.mean(status == FTA)), 2),
        "compare failed": int(np.sum(status == COMPARE_FAILED)),
        "genuine median": round(sign * g_med, 4),
        "impostor median": round(sign * float(np.median(imp)), 4) if len(imp) else float("nan"),
        "separated": bool(len(g) and len(imp) and g_med < np.median(imp)),
        "suspicious impostors": len(suspicious),
        "_suspicious_idx": suspicious,
    }
