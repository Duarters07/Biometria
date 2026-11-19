"""Thread limits for parallel workers.

Each worker process runs one image or one chunk of comparisons at a time, so every library
inside it must use a single thread; otherwise N workers x N threads compete for the cores.
This changes how the algorithms run, never what they compute.
"""

import os


def limit_threads(n: int = 1) -> None:
    for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[var] = str(n)

    import cv2

    cv2.setNumThreads(n)

    try:
        import torch

        torch.set_num_threads(n)
        torch.set_num_interop_threads(n)
    except (ImportError, RuntimeError):  # torch absent, or interop threads already set
        pass

    try:
        import onnxruntime as ort
    except ImportError:
        return
    if getattr(ort.InferenceSession, "_iris_vault_limited", False):
        return

    # A subclass, not a function: open-iris also uses ort.InferenceSession as a pydantic field type.
    class LimitedSession(ort.InferenceSession):
        _iris_vault_limited = True

        def __init__(self, path_or_bytes, sess_options=None, *args, **kwargs):
            opts = sess_options or ort.SessionOptions()
            opts.intra_op_num_threads = n
            opts.inter_op_num_threads = n
            super().__init__(path_or_bytes, opts, *args, **kwargs)

    ort.InferenceSession = LimitedSession  # open-iris looks it up as ort.InferenceSession at call time
