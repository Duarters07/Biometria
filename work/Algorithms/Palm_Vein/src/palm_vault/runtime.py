"""Thread limits for parallel workers.

Each worker process runs one image or one chunk of comparisons at a time, so every library
inside it must use a single thread; otherwise N workers x N threads compete for the cores.
This changes how the algorithms run, never what they compute.
"""

import os


def limit_threads(n: int = 1) -> None:
    for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[var] = str(n)
    try:
        import cv2

        cv2.setNumThreads(n)
    except ImportError:
        pass
