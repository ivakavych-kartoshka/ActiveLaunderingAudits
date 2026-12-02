"""RQ2 nested-panel power estimation (draft Sec. 8.2; Fig. rq2). Ported from scaffold ``panels``.

Nested panels n in {7, 8, 12, 16, 24, 32, 48, 64} are drawn from the eligible pairs with
common draws across compatible arms (same seed -> same order). The round-trip grid ends
at 32 because only the Vietnamese subset is eligible (Sec. 5).
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from fractions import Fraction
from statistics import fmean

from .. import FAMILIES
from ..data.schemas import MetricRecord, ScoredPair
from ..utils.io import stable_order
from .exact_test import paired_test

DEFAULT_SIZES: tuple[int, ...] = (7, 8, 12, 16, 24, 32, 48, 64)  # Sec. 8.2


def validate_sizes(sizes: Sequence[int]) -> list[int]:
    s = list(sizes)
    if not s or min(s) < 1 or s != sorted(set(s)):
        raise ValueError("Panel sizes must be strictly increasing positive integers")
    return s


def nested_panels(pool: Sequence[ScoredPair], sizes: Sequence[int], seed: object, draws: int,
                  alpha: Fraction = Fraction(1, 100)) -> tuple[dict[int, list[bool]], list[dict[str, object]]]:
    """Return rejection flags per n and a per-draw trace (wins, discordance, exact p, decision)."""
    sizes = validate_sizes(sizes)
    if draws < 1:
        raise ValueError("Require at least one registered panel draw")
    eligible = [n for n in sizes if n <= len(pool)]
    flags: dict[int, list[bool]] = defaultdict(list)
    trace: list[dict[str, object]] = []
    for draw in range(draws):
        order = sorted(pool, key=lambda row: stable_order(f"{seed}/{draw}", row.id))
        for n in eligible:
            sel = order[:n]
            res = paired_test([x.released for x in sel], [x.control for x in sel], alpha)
            flags[n].append(res.reject)
            trace.append({"seed": seed, "draw": draw, "n": n, **res.as_row()})
    return dict(flags), trace


def panel_metrics(scored: Iterable[ScoredPair], sizes: Sequence[int], seed: str, condition: str,
                  arm: str, draws: int, curve_condition: str = "summary",
                  alpha: Fraction = Fraction(1, 100), roundtrip_language: str = "vi",
                  curve_series: str | None = None,
                  ) -> tuple[list[MetricRecord], list[dict[str, object]]]:
    """Per-family full-panel power (Table 1 cells) and RQ2 curves (semantic family).

    - Table 1: metric 'power', series=family, key=condition, value = rejection rate at the
      largest eligible n (the full panel). For the filler arm this is reported as 'fpr'.
    - Fig. rq2: metric 'rejection', series=arm, key=n, for the semantic family in the
      curve condition (summary by default). ``curve_series`` overrides the series name so
      ablation levels do not collide.
    - Table 2 'Paired fact audit' row: metric power/fpr, series='paired', key=condition.
    """
    rows = list(scored)
    if condition == "roundtrip":
        rows = [r for r in rows if r.language == roundtrip_language]
    metrics: list[MetricRecord] = []
    trace: list[dict[str, object]] = []
    for family in FAMILIES:
        pool = [r for r in rows if r.family == family]
        if not pool:
            continue
        flags, t = nested_panels(pool, sizes, f"{seed}/{family}", draws, alpha)
        if not flags:
            raise ValueError(f"No eligible panel size for {family} (pool={len(pool)})")
        trace.extend({"family": family, **x} for x in t)
        kind = "measured" if all(r.kind == "study" for r in pool) else "fixture"
        full = max(flags)
        top = flags[full]
        name = "power" if arm == "exposed" else "fpr"
        metrics.append(MetricRecord(name, family, condition, seed, fmean(top), len(top), kind))
        if family == "semantic" and condition == curve_condition:
            metrics.extend(MetricRecord("rejection", curve_series or arm, str(n), seed, fmean(v), len(v), kind)
                           for n, v in sorted(flags.items()))
            metrics.append(MetricRecord(name, "paired", condition, seed, fmean(top), len(top), kind))
    if not metrics:
        raise ValueError("No applicable metrics; check condition and arm")
    return metrics, trace


def smallest_n_reaching(curve: dict[int, float], target: float = 0.8) -> int | None:
    """Descriptive RQ2 target: smallest tested n with power >= target; None if none reaches it."""
    for n in sorted(curve):
        if curve[n] >= target:
            return n
    return None
