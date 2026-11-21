"""Error rates from genuine and impostor scores (ISO/IEC 19795-1 terms, Module 5 concepts).

Convention: every score is turned into a distance d (lower = more similar); a pair is accepted
when d < threshold. Then, for a threshold t:

    FMR(t)  = share of impostor pairs with d <  t   (false match rate,  ~ FAR in the lectures)
    FNMR(t) = share of genuine pairs  with d >= t   (false non-match rate, ~ FRR in the lectures)

Two protocols for pairs where an image could not be processed (FTA):
    "ignored": those pairs are left out (quality of the matcher alone);
    "counted": those pairs get d = +inf, so a genuine pair is always a non-match and an impostor
               pair is never a match (what a user at the door experiences).

All rates accept per-pair weights, used by the bootstrap (resampling persons).
"""

from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np

OK = 0


@dataclass
class ScoreSet:
    """Sorted genuine and impostor distances with optional weights (for fast repeated queries)."""

    g: np.ndarray            # sorted genuine distances
    i: np.ndarray            # sorted impostor distances
    g_order: np.ndarray      # permutation that sorted the genuine pairs (to apply weights)
    i_order: np.ndarray
    g_cum: Optional[np.ndarray] = None   # cumulative weights (None = unweighted)
    i_cum: Optional[np.ndarray] = None

    @classmethod
    def from_scores(cls, score, status, genuine, score_type: str, protocol: str) -> "ScoreSet":
        d = np.asarray(score, dtype=np.float64) * (1.0 if score_type == "distance" else -1.0)
        ok = np.asarray(status) == OK
        genuine = np.asarray(genuine, bool)
        if protocol == "ignored":
            keep_g, keep_i = genuine & ok, ~genuine & ok
        elif protocol == "counted":
            d = np.where(ok, d, np.inf)
            keep_g, keep_i = genuine, ~genuine
        else:
            raise ValueError(protocol)
        g_idx, i_idx = np.flatnonzero(keep_g), np.flatnonzero(keep_i)
        g_ord, i_ord = np.argsort(d[g_idx], kind="stable"), np.argsort(d[i_idx], kind="stable")
        return cls(d[g_idx][g_ord], d[i_idx][i_ord], g_idx[g_ord], i_idx[i_ord])

    def weighted(self, pair_weights: np.ndarray) -> "ScoreSet":
        """Same scores, with a weight per original pair (order of the score file)."""
        return ScoreSet(self.g, self.i, self.g_order, self.i_order,
                        np.cumsum(pair_weights[self.g_order]), np.cumsum(pair_weights[self.i_order]))

    # cumulative mass of values strictly below t
    @staticmethod
    def _below(values, cum, t):
        k = np.searchsorted(values, t, side="left")
        if cum is None:
            return k / max(len(values), 1)
        total = cum[-1] if len(cum) else 0.0
        mass = np.where(k > 0, cum[np.maximum(k - 1, 0)], 0.0)
        return mass / total if total > 0 else np.zeros_like(mass, dtype=float)

    def fmr(self, t):
        return self._below(self.i, self.i_cum, t)

    def fnmr(self, t):
        return 1.0 - self._below(self.g, self.g_cum, t)

    @property
    def n_genuine(self) -> int:
        return len(self.g)

    @property
    def n_impostor(self) -> int:
        return len(self.i)

    def threshold_at_fmr(self, target: float) -> float:
        """Largest threshold with FMR <= target (accept d < threshold)."""
        if self.i_cum is None:
            k = int(np.floor(target * len(self.i)))
            return float(self.i[k]) if k < len(self.i) else np.inf
        limit = target * self.i_cum[-1]
        k = int(np.searchsorted(self.i_cum, limit, side="right"))
        return float(self.i[k]) if k < len(self.i) else np.inf

    def fnmr_at_fmr(self, target: float) -> float:
        return float(self.fnmr(self.threshold_at_fmr(target)))

    def eer(self) -> float:
        """Equal error rate: where FMR and FNMR cross, linearly interpolated between thresholds."""
        finite = np.concatenate([self.g[np.isfinite(self.g)], self.i[np.isfinite(self.i)]])
        if not len(finite):
            return float("nan")
        qs = np.linspace(0, 1, 4001)
        t = np.unique(np.concatenate([np.quantile(finite, qs), [finite.max() + 1e-9]]))
        diff = self.fmr(t) - self.fnmr(t)          # increases with t
        k = int(np.searchsorted(diff, 0.0))
        if k == 0:
            return float((self.fmr(t[0]) + self.fnmr(t[0])) / 2)
        if k >= len(t):
            return float((self.fmr(t[-1]) + self.fnmr(t[-1])) / 2)
        a, b = diff[k - 1], diff[k]
        w = 0.0 if b == a else -a / (b - a)
        e1 = (self.fmr(t[k - 1]) + self.fnmr(t[k - 1])) / 2
        e2 = (self.fmr(t[k]) + self.fnmr(t[k])) / 2
        return float(e1 + w * (e2 - e1))

    def det_curve(self, points: int = 400):
        """(FMR, FNMR) pairs, dense at low FMR (log-spaced impostor ranks)."""
        imp, gen = self.i[np.isfinite(self.i)], self.g[np.isfinite(self.g)]
        candidates = []
        if len(imp):
            ranks = np.unique(np.round(np.logspace(0, np.log10(len(imp)), points)).astype(int)) - 1
            candidates.append(imp[ranks])
        if len(gen):
            candidates.append(np.quantile(gen, np.linspace(0, 1, points)))
        t = np.unique(np.concatenate(candidates)) if candidates else np.array([])
        return self.fmr(t), self.fnmr(t)

    def decidability(self) -> float:
        """Daugman's d' = |mean_g - mean_i| / sqrt((var_g + var_i) / 2), finite scores only."""
        g, i = self.g[np.isfinite(self.g)], self.i[np.isfinite(self.i)]
        if len(g) < 2 or len(i) < 2:
            return float("nan")
        return float(abs(g.mean() - i.mean()) / np.sqrt((g.var() + i.var()) / 2))


def person_bootstrap(sets: Dict[str, ScoreSet], person_i: np.ndarray, person_j: np.ndarray, n_persons: int,
                     stats, reps: int = 200, seed: int = 0, alpha: float = 0.05):
    """95 % confidence intervals by resampling persons with replacement.

    A pair (a, b) gets weight count[a] * count[b], where count[p] is how many times person p was
    drawn (a genuine pair has a == b, so count[a]^2 would double-count: it gets count[a]).
    `stats(ScoreSet) -> dict of floats`. Returns {protocol: {stat: (low, high)}}.
    """
    rng = np.random.default_rng(seed)
    same = person_i == person_j
    draws = {p: {} for p in sets}
    for _ in range(reps):
        count = np.bincount(rng.integers(0, n_persons, n_persons), minlength=n_persons).astype(np.float64)
        w = np.where(same, count[person_i], count[person_i] * count[person_j])
        for protocol, s in sets.items():
            for k, v in stats(s.weighted(w)).items():
                draws[protocol].setdefault(k, []).append(v)
    lo, hi = 100 * alpha / 2, 100 * (1 - alpha / 2)
    return {p: {k: (float(np.nanpercentile(v, lo)), float(np.nanpercentile(v, hi))) for k, v in d.items()}
            for p, d in draws.items()}
