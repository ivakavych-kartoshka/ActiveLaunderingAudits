"""Numerical checks of every quantitative formal statement (Lemma 1, Theorem 1, Corollary 1, Prop. 1)."""
from fractions import Fraction

from active_laundering_audits.experiments import verify_theory as vt
from active_laundering_audits.theory.bounds import bonferroni_level, exact_size, min_discordances, min_p


def test_lemma1_enumeration():
    assert vt.check_lemma1(10)["passed"]


def test_theorem1_exact_size_all_levels():
    assert vt.check_theorem1_exact(24)["passed"]
    # attained size can be strictly below alpha because of discreteness
    assert exact_size(7, Fraction(1, 100)) == Fraction(1, 128)
    assert exact_size(0, Fraction(1)) <= 1


def test_theorem1_bruteforce():
    assert vt.check_theorem1_bruteforce(80, 8)["passed"]


def test_theorem1_montecarlo_sharp_null():
    assert vt.check_theorem1_montecarlo(3000)["passed"]


def test_corollary1():
    assert vt.check_corollary1()["passed"]
    assert min_discordances(0.01) == 7 and min_p(7) == Fraction(1, 128)
    assert min_discordances(Fraction(1, 64), strict=False) == 6


def test_prop1_bonferroni():
    assert bonferroni_level(Fraction(1, 100), 4) == Fraction(1, 400)
    assert vt.check_prop1(reps=600)["passed"]
