"""Closed forms of the draft's guarantees (Sec. 7, Appendix A).

Used by ``tests/test_theory_checks.py`` and ``experiments/verify_theory.py``.
"""
from __future__ import annotations

import math
from fractions import Fraction

from ..methods.exact_test import as_fraction, exact_p, reject


def null_distribution(m: int) -> list[Fraction]:
    """Lemma 1: under Assumption 1 and given the scores, W ~ Binomial(m, 1/2)."""
    return [Fraction(math.comb(m, k), 1 << m) for k in range(m + 1)]


def exact_size(m: int, alpha: Fraction | float | str, strict: bool = True) -> Fraction:
    """Pr_{H0}(reject | m) computed exactly from Lemma 1 (Theorem 1 says <= alpha)."""
    a = as_fraction(alpha)
    return sum((pk for k, pk in enumerate(null_distribution(m)) if reject(exact_p(k, m), a, strict)),
               Fraction(0))


def min_p(m: int) -> Fraction:
    """Corollary 1: smallest attainable tail for fixed m is 2^{-m}."""
    return Fraction(1, 1 << m)


def min_discordances(alpha: Fraction | float | str = Fraction(1, 100), strict: bool = True) -> int:
    """Corollary 1: smallest m with 2^{-m} < alpha (strict) or <= alpha. Equals 7 at 1%."""
    a = as_fraction(alpha)
    if a <= 0:
        raise ValueError("alpha must be positive to be attainable")
    m = 0
    while not reject(min_p(m), a, strict):
        m += 1
    return m


def required_wins(m: int, alpha: Fraction | float | str = Fraction(1, 100), strict: bool = True) -> int | None:
    """Smallest w with p(w, m) < alpha; None if unattainable at this m."""
    a = as_fraction(alpha)
    for w in range(m + 1):
        if reject(exact_p(w, m), a, strict):
            return w
    return None


def bonferroni_level(alpha: Fraction | float | str, k: int) -> Fraction:
    """Proposition 1: test each of K registered claims at alpha / K."""
    if k < 1:
        raise ValueError("K must be positive")
    return as_fraction(alpha) / k
