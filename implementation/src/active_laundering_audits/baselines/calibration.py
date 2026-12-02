"""Scalar-baseline calibration on disjoint negatives (draft Sec. 8; App. B 'Negative panels').

Conformal p-value p = (1 + #{cal >= s}) / (1 + |cal|); reject at p < 0.01. With fewer than
100 calibration negatives the strict 1% point is unattainable and is reported as such
rather than estimated (draft: 'Report unattainable 1% points'). Ported from scaffold
``baselines.calibrate``.
"""
from __future__ import annotations

import bisect
import math
from collections import defaultdict
from collections.abc import Iterable
from fractions import Fraction
from typing import Any

from ..data.schemas import MetricRecord, PassiveScore
from ..methods.exact_test import as_fraction
from ..utils.io import indexed


def conformal_p(score: float, calibration_sorted: list[float]) -> Fraction:
    extreme = len(calibration_sorted) - bisect.bisect_left(calibration_sorted, score)
    return Fraction(1 + extreme, 1 + len(calibration_sorted))


def min_negatives(alpha: Fraction | float | str = Fraction(1, 100)) -> int:
    """Smallest calibration size whose minimum p, 1/(1+N), is strictly below alpha."""
    a = as_fraction(alpha)
    n = 0
    while not Fraction(1, 1 + n) < a:
        n += 1
    return n


def calibrate(scores: Iterable[PassiveScore], condition: str = "summary",
              alpha: Fraction | float | str = Fraction(1, 100)
              ) -> tuple[list[MetricRecord], list[dict[str, Any]]]:
    a = as_fraction(alpha)
    rows = indexed(scores, lambda r: (r.seed, r.method, r.id))
    groups: dict[tuple[str, str], list[PassiveScore]] = defaultdict(list)
    for r in rows.values():
        if r.split not in ("calibration", "evaluation") or r.exposed not in (0, 1) or not math.isfinite(r.score):
            raise ValueError(f"invalid score record {r}")
        groups[r.method, r.seed].append(r)
    metrics: list[MetricRecord] = []
    diagnostics: list[dict[str, Any]] = []
    need = min_negatives(a)
    for (method, seed), data in sorted(groups.items()):
        cal_rows = [r for r in data if r.split == "calibration"]
        if any(r.exposed != 0 for r in cal_rows):
            raise ValueError(f"Calibration requires negative controls for {method}/{seed}")
        cal = sorted(r.score for r in cal_rows)
        if not cal:
            raise ValueError(f"No disjoint calibration negatives for {method}/{seed}")
        decisions: dict[str, list[bool]] = {"power": [], "fpr": []}
        for r in data:
            if r.split == "evaluation":
                decisions["power" if r.exposed == 1 else "fpr"].append(conformal_p(r.score, cal) < a)
        kind = "measured" if all(r.kind == "measured" for r in data) else "fixture"
        attainable = len(cal) >= need
        for key, d in decisions.items():
            if d and attainable:
                metrics.append(MetricRecord(key, method, condition, seed, sum(d) / len(d), len(d), kind))
        diagnostics.append({"method": method, "seed": seed, "calibration_negatives": len(cal),
                            "can_reach_strict_level": int(attainable),
                            "minimum_p": str(Fraction(1, 1 + len(cal))),
                            "evaluation_positives": len(decisions["power"]),
                            "evaluation_negatives": len(decisions["fpr"])})
    return metrics, diagnostics
