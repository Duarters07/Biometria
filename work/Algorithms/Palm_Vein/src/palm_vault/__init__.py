"""Evaluation of existing palm vein algorithms for FinCorp (suite and vault), and the chosen one ready to use."""


def __getattr__(name):
    # Lazy: `import palm_vault` stays light; the recognizer (and its algorithm) loads on first use.
    if name in ("PalmRecognizer", "EnrollmentError", "NotCalibratedError"):
        from . import recognizer

        return getattr(recognizer, name)
    raise AttributeError(name)
