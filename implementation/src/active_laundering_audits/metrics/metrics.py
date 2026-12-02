"""Metrics in the draft, numerically safe (empty denominators -> NaN, never a crash).

- power at alpha = 0.01 and empirical FPR on null panels (Table 1, Table 2, Fig. rq2);
- retention Pr(S=1), recall Pr(Y=1), conditional recall (RQ1);
- readability paired differences (RQ3; scaffold ``readability`` port);
- inter-rater agreement (Krippendorff's alpha, ordinal) for RQ3 reporting.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from statistics import fmean, median
from typing import Any

import numpy as np

from .. import FAMILIES
from ..data.schemas import MetricRecord, ReadabilityRating, ScoredPair
from ..utils.io import indexed
from ..utils.validation import safe_mean
from .statistics import cluster_bootstrap_mean


def rejection_rate(decisions: Iterable[bool]) -> float:
    return safe_mean(float(d) for d in decisions)


def power(decisions_exposed: Iterable[bool]) -> float:
    return rejection_rate(decisions_exposed)


def empirical_fpr(decisions_null: Iterable[bool]) -> float:
    return rejection_rate(decisions_null)


def recall_rates(scored: Iterable[ScoredPair]) -> dict[str, float]:
    """Pr(Y=1) for released canaries and, alongside, for null (never-released) candidates."""
    rows = list(scored)
    return {"released": safe_mean(r.released for r in rows), "control": safe_mean(r.control for r in rows),
            "n": float(len(rows))}


def readability_metrics(ratings: Iterable[ReadabilityRating], seed: int, draws: int,
                        min_readers: int, kind: str) -> tuple[list[MetricRecord], list[dict[str, Any]]]:
    """Within-document marked-minus-unmarked mean differences per (language, family)."""
    data = list(ratings)
    indexed(data, lambda r: (r.doc_id, r.reader_id))  # a reader rates one version of a document
    docs: dict[tuple[str, str, str], dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for r in data:
        if r.family not in FAMILIES:
            raise ValueError(f"unknown family {r.family}")
        docs[r.language, r.family, r.doc_id][r.variant].append(r.rating)
    groups: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(dict)
    for (lang, fam, doc), variants in docs.items():
        if set(variants) != {"marked", "unmarked"} or min(len(v) for v in variants.values()) < min_readers:
            raise ValueError(f"{doc}: needs >= {min_readers} independent ratings per variant")
        groups[lang, fam][doc] = [fmean(variants["marked"]) - fmean(variants["unmarked"])]
    metrics, details = [], []
    for (lang, fam), clusters in sorted(groups.items()):
        diffs = [v[0] for v in clusters.values()]
        mean, lo, hi = cluster_bootstrap_mean(clusters, draws, seed)
        metrics.append(MetricRecord("readability", lang, fam, str(seed), mean, len(diffs), kind))
        details.append({"language": lang, "family": fam, "documents": len(diffs),
                        "ratings": sum(len(v) for (lg, fm, _), vs in docs.items() if (lg, fm) == (lang, fam)
                                       for v in vs.values()),
                        "mean": mean, "median": median(diffs), "lower": lo, "upper": hi})
    if not metrics:
        raise ValueError("No readability ratings")
    return metrics, details


def krippendorff_alpha_ordinal(units: Mapping[str, Sequence[int]], categories: Sequence[int] = (1, 2, 3, 4, 5)
                               ) -> float:
    """Krippendorff's alpha with ordinal distance. ``units`` maps item -> ratings (>= 2 to pair)."""
    cats = list(categories)
    idx = {c: i for i, c in enumerate(cats)}
    k = len(cats)
    o = np.zeros((k, k))
    for vals in units.values():
        m = len(vals)
        if m < 2:
            continue
        for a in range(m):
            for b in range(m):
                if a != b:
                    o[idx[vals[a]], idx[vals[b]]] += 1.0 / (m - 1)
    n_c = o.sum(axis=1)
    n = n_c.sum()
    if n <= 1:
        return float("nan")
    delta = np.zeros((k, k))
    for c in range(k):
        for d in range(k):
            lo, hi = min(c, d), max(c, d)
            s = n_c[lo:hi + 1].sum() - (n_c[lo] + n_c[hi]) / 2
            delta[c, d] = s ** 2
    d_o = (o * delta).sum() / n
    e = np.outer(n_c, n_c) - np.diag(n_c)
    d_e = (e * delta).sum() / (n * (n - 1))
    return float("nan") if d_e == 0 else float(1 - d_o / d_e)
