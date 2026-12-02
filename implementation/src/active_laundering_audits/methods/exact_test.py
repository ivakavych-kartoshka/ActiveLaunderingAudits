"""Exact one-sided paired randomization test (draft Sec. 7; Algorithm 1, lines 5-7).

All arithmetic is in integers / ``fractions.Fraction`` as prescribed by Appendix A
'Numerical computation': the 1% decision compares 100 * numerator with 2^m.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

from ..utils.validation import check_binary


def discordance_counts(released: Sequence[int], control: Sequence[int]) -> tuple[int, int]:
    """Definition 1: D_i = Y_{i,A_i} - Y_{i,1-A_i}; m = #{D_i != 0}; w = #{D_i = 1}.

    Algorithm 1, line 5. Returns (w, m) with 0 <= w <= m <= n.
    """
    r = check_binary(released, "released scores")
    c = check_binary(control, "control scores")
    if len(r) != len(c):
        raise ValueError("released and control score lists must be aligned")
    w = sum(1 for a, b in zip(r, c, strict=True) if a - b == 1)
    m = sum(1 for a, b in zip(r, c, strict=True) if a != b)
    return w, m


def tail_numerator(w: int, m: int) -> int:
    """sum_{k=w}^{m} C(m, k) (numerator of Eq. (1))."""
    if not 0 <= w <= m:
        raise ValueError("require 0 <= w <= m")
    return sum(math.comb(m, k) for k in range(w, m + 1))


def exact_p(w: int, m: int) -> Fraction:
    """Equation (1): p = 2^{-m} sum_{k=w}^{m} C(m, k). Returns 1 when m = 0 (Theorem 1)."""
    return Fraction(tail_numerator(w, m), 1 << m)


def as_fraction(alpha: Fraction | float | str | int) -> Fraction:
    """Exact rational for a level. Floats go through ``repr`` so 0.01 becomes 1/100."""
    if isinstance(alpha, Fraction):
        return alpha
    if isinstance(alpha, float):
        return Fraction(repr(alpha))
    return Fraction(alpha)


def reject(p: Fraction, alpha: Fraction | float | str = Fraction(1, 100), strict: bool = True) -> bool:
    """Decision rule. Algorithm 1 line 7 uses the strict rule p < alpha.

    ``alpha`` is converted to an exact rational (Appendix A: integer cross-product for
    additional levels written as rationals).
    """
    a = as_fraction(alpha)
    if not 0 <= a <= 1:
        raise ValueError("alpha must lie in [0, 1]")
    # p = N / 2^m and a = u / v  ->  compare N * v with u * 2^m in integers.
    lhs = p.numerator * a.denominator
    rhs = a.numerator * p.denominator
    return lhs < rhs if strict else lhs <= rhs


@dataclass(frozen=True)
class TestResult:
    n: int
    w: int
    m: int
    p: Fraction
    alpha: Fraction
    reject: bool

    @property
    def p_float(self) -> float:
        """Floating display allowed only after the decision (Appendix A)."""
        return float(self.p)

    def as_row(self) -> dict[str, object]:
        return {"n": self.n, "wins": self.w, "discordances": self.m,
                "numerator": self.p.numerator, "denominator": self.p.denominator,
                "p_value": f"{self.p_float:.10g}", "alpha": str(self.alpha), "reject": int(self.reject)}


def paired_test(released: Sequence[int], control: Sequence[int],
                alpha: Fraction | float | str = Fraction(1, 100), strict: bool = True) -> TestResult:
    """Algorithm 1 lines 5-7 on aligned candidate scores."""
    w, m = discordance_counts(released, control)
    p = exact_p(w, m)
    a = as_fraction(alpha)
    return TestResult(n=len(released), w=w, m=m, p=p, alpha=a, reject=reject(p, a, strict))


def brute_force_p(released: Sequence[int], control: Sequence[int]) -> Fraction:
    """Exhaustive permutation tail over all 2^n joint assignments (definition of 'exact').

    Swapping the release label of pair i swaps (Y_i0, Y_i1) roles, which flips D_i.
    Exponential in n; used only by tests and theory checks (Appendix A proof of Thm 1).
    """
    r = check_binary(released)
    c = check_binary(control)
    n = len(r)
    obs = sum(1 for a, b in zip(r, c, strict=True) if a > b)
    hits = 0
    for mask in range(1 << n):
        wins = 0
        for i in range(n):
            a, b = (c[i], r[i]) if (mask >> i) & 1 else (r[i], c[i])
            wins += a > b
        hits += wins >= obs
    return Fraction(hits, 1 << n)
