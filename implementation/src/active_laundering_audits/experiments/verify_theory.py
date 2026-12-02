"""Numerical checks of every quantitative formal statement (draft Sec. 7, Appendix A).

Checks (each recorded with pass/fail in ``theory_checks.csv``):
  L1  Lemma 1      exhaustive enumeration: W | scores ~ Binomial(m, 1/2) for m <= 12
  T1a Theorem 1    exact size Pr(p <= a) <= a and Pr(p < a) <= a, all m <= 40, grid of a
  T1b Theorem 1    Eq. (1) equals the exhaustive 2^n permutation tail on random small panels
  T1c Theorem 1    Monte Carlo under the sharp null with candidate preferences (simulator)
  C1  Corollary 1  min p = 2^-m; seven discordances necessary; (m=7,w=6) fails; (7,7) passes
  P1  Prop. 1      Bonferroni FWER <= alpha by Monte Carlo over K dependent true nulls
A failing check is reported as a possible paper inconsistency, never hidden.
"""
from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

import numpy as np

from ..methods.exact_test import brute_force_p, exact_p, paired_test
from ..theory.bounds import exact_size, min_discordances, min_p, null_distribution, required_wins

ALPHAS = (Fraction(1, 100), Fraction(1, 20), Fraction(1, 10), Fraction(1, 2), Fraction(0), Fraction(1))


def check_lemma1(max_m: int = 12) -> dict[str, Any]:
    ok = True
    for m in range(max_m + 1):
        counts = [0] * (m + 1)
        for mask in range(1 << m):
            counts[bin(mask).count("1")] += 1
        ok &= [Fraction(c, 1 << m) for c in counts] == null_distribution(m)
    return {"check": "L1", "statement": "Lemma 1", "passed": ok, "detail": f"m=0..{max_m} exhaustive"}


def check_theorem1_exact(max_m: int = 40) -> dict[str, Any]:
    worst = Fraction(-1)
    for m in range(max_m + 1):
        for a in ALPHAS:
            for strict in (True, False):
                worst = max(worst, exact_size(m, a, strict) - a)
    return {"check": "T1a", "statement": "Theorem 1 (exact size)", "passed": worst <= 0,
            "detail": f"max(size - alpha) = {float(worst):.3g} over m<=40"}


def check_theorem1_bruteforce(trials: int = 300, max_n: int = 10, seed: int = 0) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    ok = True
    for _ in range(trials):
        n = int(rng.integers(0, max_n + 1))
        r, c = rng.integers(0, 2, n).tolist(), rng.integers(0, 2, n).tolist()
        res = paired_test(r, c)
        ok &= res.p == brute_force_p(r, c)
    return {"check": "T1b", "statement": "Theorem 1 / Eq. (1) equals exhaustive tail", "passed": ok,
            "detail": f"{trials} random panels, n<= {max_n}"}


def check_theorem1_montecarlo(reps: int = 20000, n: int = 64, seed: int = 1) -> dict[str, Any]:
    """Sharp null with heterogeneous, assignment-independent candidate recall."""
    rng = np.random.default_rng(seed)
    pref = rng.uniform(0, 0.6, size=(n, 2))  # model may prefer one candidate (allowed by H0)
    y = (rng.random((n, 2)) < pref).astype(int)  # fixed score vector
    rej = 0
    for _ in range(reps):
        a = rng.integers(0, 2, n)
        rel = y[np.arange(n), a]
        ctl = y[np.arange(n), 1 - a]
        rej += paired_test(rel.tolist(), ctl.tolist()).reject
    rate = rej / reps
    se = math.sqrt(0.01 * 0.99 / reps)
    return {"check": "T1c", "statement": "Theorem 1 (Monte Carlo, sharp null)", "passed": rate <= 0.01 + 3 * se,
            "detail": f"empirical size {rate:.4f} (tolerance 0.01 + 3 SE = {0.01 + 3 * se:.4f}), reps={reps}"}


def check_corollary1() -> dict[str, Any]:
    ok = all(min_p(m) == exact_p(m, m) == Fraction(1, 2 ** m) for m in range(30))
    ok &= min_discordances(Fraction(1, 100)) == 7
    ok &= exact_p(6, 7) == Fraction(8, 128) and not paired_test([1] * 6 + [0], [0] * 6 + [1]).reject
    ok &= paired_test([1] * 7, [0] * 7).reject and paired_test([1] * 7, [0] * 7).p == Fraction(1, 128)
    ok &= required_wins(6) is None and required_wins(7) == 7
    ok &= not paired_test([1] * 6, [0] * 6).reject  # 2^-6 = 1/64 > 0.01
    ok &= paired_test([1] * 7 + [0] * 20, [0] * 7 + [0] * 20).reject  # ties do not change the threshold
    return {"check": "C1", "statement": "Corollary 1", "passed": ok,
            "detail": "min p=2^-m; m*=7 at 1%; (7,6) p=1/16 fails; (7,7) p=1/128 passes; ties irrelevant"}


def check_prop1(k: int = 5, reps: int = 4000, n: int = 32, seed: int = 2) -> dict[str, Any]:
    """K true-null tests that share the same assignment bits (dependent tests)."""
    rng = np.random.default_rng(seed)
    alpha = Fraction(1, 10)
    level = alpha / k
    ys = [(rng.random((n, 2)) < rng.uniform(0, .6, (n, 2))).astype(int) for _ in range(k)]
    any_rej = 0
    for _ in range(reps):
        a = rng.integers(0, 2, n)
        rejected = False
        for y in ys:
            p = paired_test(y[np.arange(n), a].tolist(), y[np.arange(n), 1 - a].tolist()).p
            rejected |= p <= level
        any_rej += rejected
    rate = any_rej / reps
    se = math.sqrt(float(alpha) * (1 - float(alpha)) / reps)
    return {"check": "P1", "statement": "Proposition 1 (Bonferroni FWER)", "passed": rate <= float(alpha) + 3 * se,
            "detail": f"FWER {rate:.4f} vs alpha {float(alpha)} (+3SE), K={k}, dependent tests"}


def run_all(quick: bool = False) -> list[dict[str, Any]]:
    return [check_lemma1(10 if quick else 12), check_theorem1_exact(20 if quick else 40),
            check_theorem1_bruteforce(100 if quick else 300),
            check_theorem1_montecarlo(3000 if quick else 20000), check_corollary1(),
            check_prop1(reps=800 if quick else 4000)]
