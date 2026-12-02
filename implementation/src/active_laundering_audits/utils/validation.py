"""Small validation helpers shared by modules."""
from __future__ import annotations

import math
from collections.abc import Iterable


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_binary(values: Iterable[int], name: str = "values") -> list[int]:
    out = [int(v) for v in values]
    require(all(v in (0, 1) for v in out), f"{name} must be binary 0/1")
    return out


def check_probability(value: float, name: str) -> float:
    require(math.isfinite(value) and 0.0 <= value <= 1.0, f"{name} must lie in [0, 1]")
    return value


def safe_mean(values: Iterable[float]) -> float:
    """Mean that returns NaN for an empty input instead of raising."""
    vals = list(values)
    return float(sum(vals) / len(vals)) if vals else float("nan")


def safe_ratio(numerator: float, denominator: float) -> float:
    return float(numerator / denominator) if denominator else float("nan")
