"""Evaluation of existing iris algorithms for the FinCorp vault, and the chosen one ready to use."""


def __getattr__(name):
    # Lazy: `import iris_vault` stays light; the recognizer (and its algorithm) loads on first use.
    if name in ("IrisRecognizer", "EnrollmentError", "NotCalibratedError"):
        from . import recognizer

        return getattr(recognizer, name)
    raise AttributeError(name)
