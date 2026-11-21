"""Phase 4a: extract the template of every image of a dataset with one algorithm.

Templates go to cache/templates/<algorithm>/<dataset>/<image md5>.npz (git-ignored), one file
per image, so an interrupted run resumes where it stopped. Every image gets a line in
results/extraction/<algorithm>_<dataset>.csv:

    image_id, status (ok | fta), reason (why it failed), seconds

An unexpected error inside an algorithm is recorded as fta with reason "error: <type>" instead
of stopping the run, and reported separately so it can be investigated.
"""

import multiprocessing as mp
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from tqdm import tqdm

from ..paths import CACHE, ROOT, RESULTS

_ALGO = None


def template_dir(algorithm: str, dataset: str) -> Path:
    return CACHE / "templates" / algorithm / dataset


def log_path(algorithm: str, dataset: str) -> Path:
    return RESULTS / "extraction" / f"{algorithm}_{dataset}.csv"


def _init_worker(algorithm: str) -> None:
    global _ALGO
    from ..algorithms.registry import get_algorithm
    from ..runtime import limit_threads

    limit_threads(1)
    _ALGO = get_algorithm(algorithm)


def _extract_one(task):
    image_id, path, hand, out = task
    from ..algorithms.base import ExtractionFailure, load_gray

    t0 = time.perf_counter()
    try:
        template = _ALGO.extract(load_gray(ROOT / "data" / path), hand, image_id=image_id)
        np.savez_compressed(out, **template)
        status, reason = "ok", ""
    except ExtractionFailure as e:
        status, reason = "fta", e.reason
    except Exception as e:  # noqa: BLE001  (unexpected algorithm error: recorded, run continues)
        status, reason = "fta", f"error: {type(e).__name__}: {str(e)[:120]}"
    return image_id, status, reason, round(time.perf_counter() - t0, 3)


def extract_dataset(algorithm: str, dataset: str, workers: int = 8, limit: Optional[int] = None) -> pd.DataFrame:
    manifest = pd.read_csv(RESULTS / "manifests" / f"{dataset}.csv", dtype=str, keep_default_na=False)
    if limit:
        manifest = manifest.head(limit)
    out_dir = template_dir(algorithm, dataset)
    out_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_path(algorithm, dataset)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    previous = pd.read_csv(log_file, dtype=str, keep_default_na=False) if log_file.exists() else pd.DataFrame(
        columns=["image_id", "status", "reason", "seconds"])
    done_fta = set(previous.loc[previous["status"] == "fta", "image_id"])
    tasks = []
    for r in manifest.itertuples():
        out = out_dir / f"{r.md5}.npz"
        if out.exists() or r.image_id in done_fta:
            continue  # resume: already extracted or already known to fail
        tasks.append((r.image_id, r.path, r.hand, str(out)))

    rows = []
    if tasks:
        # ProcessPoolExecutor (not multiprocessing.Pool): if the initializer fails it raises
        # BrokenProcessPool instead of silently restarting workers forever.
        with ProcessPoolExecutor(workers, mp_context=mp.get_context("fork"),
                                 initializer=_init_worker, initargs=(algorithm,)) as pool:
            for row in tqdm(pool.map(_extract_one, tasks, chunksize=4), total=len(tasks),
                            desc=f"extract {algorithm}/{dataset}", unit="img"):
                rows.append(row)

    new = pd.DataFrame(rows, columns=["image_id", "status", "reason", "seconds"])
    parts = [df for df in (previous, new) if len(df)]
    log = pd.concat(parts, ignore_index=True) if parts else new
    log = log.drop_duplicates("image_id", keep="last")
    # images extracted in a previous run whose log line was lost: mark ok
    known = set(log["image_id"])
    for r in manifest.itertuples():
        if r.image_id not in known and (out_dir / f"{r.md5}.npz").exists():
            log.loc[len(log)] = [r.image_id, "ok", "", ""]
    log = log[log["image_id"].isin(set(manifest["image_id"]))].sort_values("image_id")
    log.to_csv(log_file, index=False)
    return log
