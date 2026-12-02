"""Statistical utilities: exact intervals, clustered bootstrap, seed aggregation, multiplicity.

Draft locations: Sec. 8 'Baselines and access' (training-seed means and SDs),
Sec. 8.3 / App. B 'Readability rubric' (document-clustered bootstrap with fixed seed),
Proposition 1 (Bonferroni), Sec. 7 (Holm if declared before evaluation).
"""
from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from fractions import Fraction
from statistics import fmean, median, stdev

from scipy import stats

from ..methods.exact_test import as_fraction


def clopper_pearson(k: int, n: int, level: float = 0.95) -> tuple[float, float]:
    """Exact binomial interval; (nan, nan) when n == 0."""
    if n == 0:
        return float("nan"), float("nan")
    if not 0 <= k <= n:
        raise ValueError("require 0 <= k <= n")
    a = 1 - level
    lo = 0.0 if k == 0 else float(stats.beta.ppf(a / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(1 - a / 2, k + 1, n - k))
    return lo, hi


def seed_aggregate(values: Sequence[float]) -> dict[str, float | int]:
    """Mean and sample SD over training seeds (SD undefined with one seed -> nan)."""
    vals = [v for v in values if not math.isnan(v)]
    return {"mean": fmean(vals) if vals else float("nan"),
            "sd": stdev(vals) if len(vals) > 1 else float("nan"), "seeds": len(vals)}


def cluster_bootstrap_mean(clusters: Mapping[str, Sequence[float]], draws: int, seed: int,
                           level: float = 0.95) -> tuple[float, float, float]:
    """Mean of cluster means with a percentile bootstrap over clusters (documents)."""
    if draws < 100:
        raise ValueError("Use at least 100 bootstrap draws")
    keys = sorted(clusters)
    if not keys:
        return float("nan"), float("nan"), float("nan")
    means = [fmean(clusters[k]) for k in keys]
    rng = random.Random(seed)
    boot = sorted(fmean(rng.choices(means, k=len(means))) for _ in range(draws))
    lo_i = max(0, math.ceil((1 - level) / 2 * draws) - 1)
    hi_i = min(draws - 1, math.ceil((1 + level) / 2 * draws) - 1)
    return fmean(means), boot[lo_i], boot[hi_i]


def two_way_cluster_bootstrap(rows: Sequence[tuple[str, str, float]], draws: int, seed: int,
                              level: float = 0.95) -> tuple[float, float, float]:
    """Sensitivity: resample documents and readers independently (App. B). rows=(doc, reader, diff)."""
    if not rows:
        return float("nan"), float("nan"), float("nan")
    docs = sorted({r[0] for r in rows})
    readers = sorted({r[1] for r in rows})
    rng = random.Random(seed)
    est = fmean(r[2] for r in rows)
    boot = []
    for _ in range(draws):
        dw = {d: c for d, c in _counts(rng.choices(docs, k=len(docs))).items()}
        rw = {r: c for r, c in _counts(rng.choices(readers, k=len(readers))).items()}
        num = sum(dw.get(d, 0) * rw.get(r, 0) * v for d, r, v in rows)
        den = sum(dw.get(d, 0) * rw.get(r, 0) for d, r, _ in rows)
        if den:
            boot.append(num / den)
    boot.sort()
    if not boot:
        return est, float("nan"), float("nan")
    k = len(boot)
    return est, boot[max(0, math.ceil((1 - level) / 2 * k) - 1)], boot[min(k - 1, math.ceil((1 + level) / 2 * k) - 1)]


def _counts(items: Sequence[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for it in items:
        out[it] = out.get(it, 0) + 1
    return out


def bonferroni(pvalues: Sequence[Fraction], alpha: Fraction | float | str) -> list[bool]:
    """Proposition 1: reject p_k <= alpha / K (inclusive, as in the proposition)."""
    k = len(pvalues)
    if k == 0:
        return []
    level = as_fraction(alpha) / k
    return [p <= level for p in pvalues]


def holm(pvalues: Sequence[Fraction], alpha: Fraction | float | str) -> list[bool]:
    """Holm step-down at FWER alpha (usable if declared before evaluation; Sec. 7)."""
    a = as_fraction(alpha)
    k = len(pvalues)
    order = sorted(range(k), key=lambda i: pvalues[i])
    out = [False] * k
    for rank, i in enumerate(order):
        if pvalues[i] <= a / (k - rank):
            out[i] = True
        else:
            break
    return out


def describe_paired(diffs: Sequence[float]) -> dict[str, float | int]:
    if not diffs:
        return {"n": 0, "mean": float("nan"), "median": float("nan"), "sd": float("nan")}
    return {"n": len(diffs), "mean": fmean(diffs), "median": median(diffs),
            "sd": stdev(diffs) if len(diffs) > 1 else float("nan")}
